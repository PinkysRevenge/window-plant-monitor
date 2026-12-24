"""Command line: python -m plantmon [--dry-run] {run,status,find-plug,calibrate-led,review-now}"""

import argparse
import asyncio
import logging
import msvcrt
import sys
import time
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler

from .config import ROOT, load_config, save_value
from .db import Database
from .esp import PlantCam
from .plug import GrowLightPlug, PlugError, discover
from .service import Service, Sunlight, pot_entity

log = logging.getLogger("plantmon")


def set_up_logging(name: str, verbose: bool):
    (ROOT / "logs").mkdir(exist_ok=True)
    handlers = [TimedRotatingFileHandler(ROOT / "logs" / name, when="midnight", backupCount=30,
                                         encoding="utf-8")]
    if sys.stderr is not None:  # pythonw.exe has no console
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.WARNING, handlers=handlers,
                        format="%(asctime)s %(levelname)-7s %(message)s")
    log.setLevel(logging.DEBUG if verbose else logging.INFO)


def lock(path):
    """Stop two copies of the service from fighting over the lights."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "w")
    try:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        return None
    return handle


async def run(cfg, db, args) -> int:
    data = ROOT / "data" / ("dry-run" if args.dry_run else "")
    held = lock(data / "service.lock")
    if held is None:
        log.error("The service is already running")
        return 1
    service = Service(cfg, db, args.dry_run)
    try:
        if args.minutes:
            await asyncio.wait_for(service.run(), args.minutes * 60)
        else:
            await service.run()
    except TimeoutError:
        log.info("Stopped after %g minutes", args.minutes)
    return 0


async def find_plug(cfg, db, args) -> int:
    devices = await discover()
    for ip, model, alias in devices:
        print(f"{ip:16} {model:10} {alias or '(login refused: set KASA_USERNAME and KASA_PASSWORD)'}")
    if not devices:
        print("No Kasa devices answered")
    if not cfg.lights.plug_alias:
        print("\nSet lights.plug_alias in config.yaml to your grow light's name, then run this again.")
        return 1
    plug = GrowLightPlug(cfg)
    try:
        print(f"\n{cfg.lights.plug_alias!r} is {'on' if await plug.is_on() else 'off'} "
              f"at {cfg.lights.plug_host}")
        return 0
    except PlugError as err:
        print(f"\n{err}")
        return 1
    finally:
        await plug.close()


async def calibrate_led(cfg, db, args) -> int:
    sunlight = Sunlight(db, cfg)
    now = datetime.now(sunlight.tz)
    sunrise, sunset = sunlight.sun_times(now.date())
    if sunrise < now < sunset:
        log.error("It's still light out (sunset is %s). Run this after dark.", f"{sunset:%H:%M}")
        return 1
    lights = cfg.lights
    if not lights.window_start <= now.time() < lights.window_end and not args.allow_after_hours:
        log.error("Lights are never on outside %s to %s. Add --allow-after-hours to turn them on "
                  "for these 3 minutes anyway.", f"{lights.window_start:%H:%M}",
                  f"{lights.window_end:%H:%M}")
        return 1
    if args.dry_run:
        log.info("DRY RUN: would turn the lights on, wait 60 s, average %s for 2 minutes and "
                 "save it as led_lux_at_canopy", cfg.esp32.light_entity)
        return 0

    readings = []
    cam = PlantCam(cfg, lambda name, value: readings.append((time.time(), value))
                   if name == cfg.esp32.light_entity else None)
    plug = GrowLightPlug(cfg)
    db.set_state("calibrating_until", time.time() + 300)  # the service leaves the lights alone
    await cam.start()
    try:
        await plug.switch(True)
        db.add_plug(time.time(), True)
        log.info("Lights on. Hold the sensor at soil level for 3 minutes.")
        await asyncio.sleep(60)
        measure_from = time.time()
        log.info("Measuring for 2 minutes")
        await asyncio.sleep(120)
    except PlugError as err:
        log.error("%s", err)
        return 1
    finally:
        try:
            await plug.switch(False)
            db.add_plug(time.time(), False)
        except PlugError as err:
            log.error("COULD NOT TURN THE LIGHTS OFF, do it by hand: %s", err)
        await plug.close()
        await cam.stop()
        db.set_state("calibrating_until", 0)
    values = [v for ts, v in readings if ts >= measure_from]
    if not values or sum(values) / len(values) < 50:
        log.error("Not saved: %s", f"the average was too low, readings {values}" if values
                  else "no readings arrived from the ESP32")
        return 1
    lux = round(sum(values) / len(values))
    save_value("led_lux_at_canopy", lux)
    log.info("Saved led_lux_at_canopy: %d (from %d readings). %.0f umol/m2/s, %.2f mol/m2 per hour.",
             lux, len(values), lux * lights.led_ppfd_per_lux, lux * lights.led_ppfd_per_lux * 0.0036)
    return 0


async def review_now(cfg, db, args) -> int:
    service = Service(cfg, db, args.dry_run)
    now = datetime.now(service.sunlight.tz)
    if cfg.review.flash_brightness_percent and not args.dry_run:
        await service.cam.start()
        await asyncio.sleep(10)
    try:
        await service.do_review(now)
        await service.file_review_tasks(now.date().isoformat())
    finally:
        await service.cam.stop()
    return 0


async def status(cfg, db, args) -> int:
    sunlight = Sunlight(db, cfg)
    now = datetime.now(sunlight.tz)
    ts, start = now.timestamp(), sunlight.midnight(now.date()).timestamp()

    def age(row_ts):
        return f"{(ts - row_ts) / 60:.0f} min ago"

    for entity in [cfg.esp32.light_entity, *map(pot_entity, cfg.enabled_pots), "WiFi Signal"]:
        row = db.latest(entity)
        print(f"{entity:18} {f'{row[1]:.0f}  ({age(row[0])})' if row else 'no readings yet'}")
    plug = db.plug_states(ts - 86400, ts)
    is_on = bool(plug and plug[-1][1])
    print(f"{'Grow lights':18} "
          f"{f'{'on' if is_on else 'off'}  ({age(plug[-1][0])})' if plug else 'no contact in 24 h'}")
    print(f"{'DLI today':18} sun {sunlight.sun_dli(start, ts):.2f}, LED {sunlight.led_dli(start, ts):.2f}, "
          f"target {cfg.lights.target_dli}")
    plan = sunlight.plan(now, is_on)
    print(f"{'Light plan':18} "
          f"{f'on {plan.start:%H:%M} to {plan.end:%H:%M}' if plan.start else 'off'}  ({plan.reason})")
    print(f"{'Open tasks':18} {', '.join(c for _, c in db.open_tasks()) or 'none'}")
    review = db.last_review()
    print(f"{'Last review':18} {f'{review[0]}: {review[2]}' if review else 'none yet'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="plantmon", description="Window plant monitor service")
    parser.add_argument("--dry-run", action="store_true",
                        help="log what would be done; switch, create and send nothing")
    parser.add_argument("--verbose", action="store_true", help="also log every reading")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("run", help="run the service")
    p.add_argument("--minutes", type=float, help="stop after this long (for testing)")
    p.set_defaults(func=run)
    commands.add_parser("status", help="show the latest readings, DLI and light plan").set_defaults(func=status)
    commands.add_parser("find-plug", help="list Kasa plugs and save the grow light's IP").set_defaults(func=find_plug)
    p = commands.add_parser("calibrate-led", help="measure the grow lights at soil level (after dark)")
    p.add_argument("--allow-after-hours", action="store_true")
    p.set_defaults(func=calibrate_led)
    commands.add_parser("review-now", help="take and review today's photo now").set_defaults(func=review_now)
    args = parser.parse_args()

    set_up_logging("dry-run.log" if args.dry_run else
                   "service.log" if args.command == "run" else "cli.log", args.verbose)
    try:
        cfg = load_config()
        db = Database(ROOT / "data" / ("dry-run/plant.db" if args.dry_run else "plant.db"))
        return asyncio.run(args.func(cfg, db, args))
    except KeyboardInterrupt:
        return 0
    except Exception:
        log.exception("Stopped by an error")
        return 1


if __name__ == "__main__":
    sys.exit(main())
