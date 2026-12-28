"""The long-running service: ties the devices, the light plan and the tasks together."""

import asyncio
import logging
import os
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import light
from .config import CONFIG_PATH, ROOT, load_config
from .esp import PlantCam, shrink
from .plug import GrowLightPlug, PlugError
from .review import review_photo
from .todoist import TaskManager, TodoistClient

log = logging.getLogger(__name__)
HISTORY_DAYS = 14


def pot_entity(pot):
    return f"Pot {pot} Moisture"


def ignored_entity(name: str, cfg) -> bool:
    """True for the readings of pots that aren't enabled."""
    return any(name.startswith(f"Pot {n} ") for n in cfg.pots if n not in cfg.enabled_pots)


def dry_minutes(samples, threshold: float, now: float) -> float:
    """How long the latest unbroken run of readings below threshold has lasted, in minutes."""
    if not samples or now - samples[-1][0] > 600:
        return 0.0
    run_start = None
    newer = samples[-1][0]
    for ts, value in reversed(samples):
        if value >= threshold or newer - ts > 600:
            break
        run_start = newer = ts
    return (now - run_start) / 60 if run_start is not None else 0.0


class Sunlight:
    """DLI and light-plan inputs computed from the database."""

    def __init__(self, db, cfg):
        self.db, self.cfg = db, cfg
        self.tz = ZoneInfo(cfg.location.timezone)

    def midnight(self, day) -> datetime:
        return datetime(day.year, day.month, day.day, tzinfo=self.tz)

    def sun_times(self, day):
        loc = self.cfg.location
        return tuple(t.astimezone(self.tz) for t in light.sun_times(day, loc.latitude, loc.longitude))

    def sun_dli(self, start: float, end: float) -> float:
        """Sunlight between start and end. Light outside sunrise to sunset is lamps, so it isn't counted."""
        total, day = 0.0, datetime.fromtimestamp(start, self.tz).date()
        while day <= datetime.fromtimestamp(end, self.tz).date():
            rise, set_ = (t.timestamp() for t in self.sun_times(day))
            lo, hi = max(start, rise), min(end, set_)
            if lo < hi:
                lux = self.db.readings(self.cfg.esp32.light_entity, lo, hi)
                total += light.dli(lux, self.cfg.lights.sun_ppfd_per_lux, lo, hi)
            day += timedelta(days=1)
        return total

    def led_hours(self, start: float, end: float) -> float:
        return light.integrate(self.db.plug_states(start, end), start, end) / 3600

    def led_dli(self, start: float, end: float) -> float:
        ppfd = (self.cfg.lights.led_lux_at_canopy or 0) * self.cfg.lights.led_ppfd_per_lux
        return self.led_hours(start, end) * 3600 * ppfd / 1e6

    def history(self, now: datetime):
        """(sun DLI before this time of day, after it) for recent days with good data."""
        result = []
        for back in range(1, HISTORY_DAYS + 1):
            day = now.date() - timedelta(days=back)
            rise, set_ = (t.timestamp() for t in self.sun_times(day))
            lux = self.db.readings(self.cfg.esp32.light_entity, rise, set_)
            if light.integrate([(ts, 1) for ts, _ in lux], rise, set_) < 0.8 * (set_ - rise):
                continue
            split = datetime.combine(day, now.time(), tzinfo=self.tz).timestamp()
            per_lux = self.cfg.lights.sun_ppfd_per_lux
            result.append((light.dli(lux, per_lux, rise, split), light.dli(lux, per_lux, split, set_)))
        return result

    def plan(self, now: datetime, currently_on: bool) -> light.Plan:
        ts, start = now.timestamp(), self.midnight(now.date()).timestamp()
        rise, set_ = self.sun_times(now.date())
        sun = self.sun_dli(start, ts)
        recent = self.db.readings(self.cfg.esp32.light_entity, ts - 1800, ts)
        recent_ppfd = (sum(v for _, v in recent) / len(recent) * self.cfg.lights.sun_ppfd_per_lux
                       if recent else 0.0)
        to_come = light.estimate_sun_to_come(sun, self.history(now), recent_ppfd,
                                             (set_ - now).total_seconds())
        first_on = next((t for t, on in self.db.plug_states(start, ts) if on), None)
        return light.plan_lights(
            now, sunrise=rise, first_led_on=datetime.fromtimestamp(first_on, self.tz) if first_on else None,
            dli_so_far=sun + self.led_dli(start, ts), sun_to_come=to_come,
            currently_on=currently_on, cfg=self.cfg.lights)

    def conditions(self, now: float) -> dict:
        """The last 24 hours, for the daily review."""
        start = now - 86400
        sun, led = self.sun_dli(start, now), self.led_dli(start, now)
        moisture = {}
        for pot in self.cfg.enabled_pots:
            values = [v for _, v in self.db.readings(pot_entity(pot), start, now)]
            moisture[f"pot {pot}"] = ({"min": round(min(values)), "max": round(max(values))}
                                      if values else "no readings")
        return {
            "sun_dli_mol_m2": round(sun, 2),
            "led_dli_mol_m2": round(led, 2) if self.cfg.lights.led_lux_at_canopy else "not calibrated",
            "target_dli_mol_m2": self.cfg.lights.target_dli,
            "led_hours": round(self.led_hours(start, now), 1),
            "hours_of_light_data": round(light.integrate(
                [(t, 1) for t, _ in self.db.readings(self.cfg.esp32.light_entity, start, now)],
                start, now) / 3600, 1),
            "soil_moisture_percent": moisture,
        }


class Service:
    def __init__(self, cfg, db, dry_run: bool):
        self.db, self.dry_run = db, dry_run
        self.plug = GrowLightPlug(cfg)
        self.tasks = TaskManager(db, TodoistClient(), dry_run)
        self.data_dir = ROOT / "data" / ("dry-run" if dry_run else "")
        self._use(cfg)
        self.cam = PlantCam(cfg, self.on_reading)
        self.config_mtime = CONFIG_PATH.stat().st_mtime
        # the offline clocks start now
        self.last_reading = self.last_light = self.last_plug_ok = time.time()
        self.plan = None
        self.next_plan = 0.0
        self.last_logged = {}

    def _use(self, cfg):
        self.cfg = cfg
        self.sunlight = Sunlight(self.db, cfg)
        self.plug.cfg = cfg.lights

    def log_change(self, topic, level, message):
        """Log a message only when it differs from the last one on the same topic."""
        if self.last_logged.get(topic) != message:
            self.last_logged[topic] = message
            log.log(level, message)

    def calibrating(self) -> bool:
        return time.time() < self.db.get_state("calibrating_until")

    def on_reading(self, name, value):
        self.last_reading = time.time()
        if ignored_entity(name, self.cfg):
            return
        if name == self.cfg.esp32.light_entity:
            self.last_light = self.last_reading
        if name == self.cfg.esp32.light_entity and self.calibrating():
            return  # the sensor is under the LEDs, so this isn't sunlight
        self.db.add_reading(self.last_reading, name, value)
        log.debug("%s = %s", name, value)

    async def run(self):
        log.info("Starting%s, enabled pots: %s", " in DRY RUN mode" if self.dry_run else "",
                 self.cfg.enabled_pots)
        for name in ("KASA_USERNAME", "KASA_PASSWORD", "TODOIST_API_TOKEN", "ANTHROPIC_API_KEY"):
            if not os.environ.get(name):
                log.warning("Environment variable %s is not set", name)
        await self.cam.start()
        try:
            async with asyncio.TaskGroup() as group:
                group.create_task(self._repeat(self.control_lights, self._seconds_to_next_check))
                group.create_task(self._repeat(self.check_tasks, lambda: 300, first_delay=20))
                group.create_task(self._repeat(self.check_review, lambda: 600, first_delay=20))
        finally:
            await self._shut_down()

    async def _repeat(self, job, delay, first_delay=0):
        """Run job forever. An error in one round is logged and the next round still runs."""
        await asyncio.sleep(first_delay)
        while True:
            try:
                await job()
            except Exception:
                log.exception("%s failed, will retry", job.__name__)
            await asyncio.sleep(delay())

    async def _shut_down(self):
        try:
            if not self.dry_run and self.plan and self.plug.device and await self.plug.is_on():
                log.info("Stopping: turning the lights off")
                await self.plug.switch(False)
        except PlugError as err:
            log.error("Couldn't turn the lights off while stopping: %s", err)
        await self.plug.close()
        await self.cam.stop()

    # --- lights ---

    def _seconds_to_next_check(self) -> float:
        """Every minute, but wake exactly when the lights are due off."""
        wait = 60.0
        if self.plan:
            to_end = self.plan.end.timestamp() - time.time()
            if 0 < to_end < wait:
                wait = to_end + 0.05
        return wait

    def reload_config(self):
        mtime = CONFIG_PATH.stat().st_mtime
        if mtime != self.config_mtime:
            self.config_mtime = mtime
            try:
                self._use(load_config())
                log.info("Reloaded config.yaml")
            except Exception:
                log.exception("config.yaml has an error, keeping the previous settings")

    async def control_lights(self):
        if self.calibrating():
            return
        try:
            is_on = await self.plug.is_on()
            self.last_plug_ok = time.time()
            self.db.add_plug(self.last_plug_ok, is_on)
        except PlugError as err:
            self.log_change("plug", logging.ERROR, f"Grow light plug unavailable: {err}")
            is_on = None
        now = datetime.now(self.sunlight.tz)
        if self.plan is None or time.time() >= self.next_plan or now.date() != self.plan.end.date():
            self.reload_config()
            self.plan = self.sunlight.plan(now, bool(is_on))
            self.next_plan = time.time() + self.cfg.lights.replan_minutes * 60
            when = (f"on {self.plan.start:%H:%M} to {self.plan.end:%H:%M}" if self.plan.start
                    else "off")
            uncalibrated = self.cfg.lights.led_lux_at_canopy is None
            log.log(logging.WARNING if uncalibrated else logging.INFO,
                    "Light plan: %s (%s)", when, self.plan.reason)
        if is_on is None:
            return
        self.log_change("plug", logging.INFO, "Grow light plug reachable")
        want_on = self.plan.wants_on(now)
        if want_on == is_on:
            self.last_logged.pop("switch", None)
        elif self.dry_run:
            self.log_change("switch", logging.INFO,
                            f"DRY RUN: would turn the lights {'on' if want_on else 'off'}")
        else:
            await self.plug.switch(want_on)
            self.db.add_plug(time.time(), want_on)
            log.info("Lights %s", "on" if want_on else "off")

    # --- watering and health ---

    async def check_tasks(self):
        now, watering = time.time(), self.cfg.watering
        for pot in self.cfg.enabled_pots:
            key = f"refill:{pot}"
            samples = self.db.readings(pot_entity(pot), now - 6 * 3600, now)
            if dry_minutes(samples, watering.dry_below_percent, now) >= watering.dry_for_minutes:
                await self.tasks.ensure(key, f"Refill pot {pot}", watering.recreate_after_hours,
                                        description=f"Add {watering.reservoir_cups:g} cups of water "
                                                    "to fill the reservoir.")
            elif (samples and now - samples[-1][0] < 600
                  and samples[-1][1] > watering.dry_below_percent + watering.recovered_margin):
                await self.tasks.resolve(key)
        limit = self.cfg.health.offline_minutes * 60
        if now - self.last_reading > limit:
            await self.tasks.ensure("offline:cam", "Plant cam offline", watering.recreate_after_hours)
        elif now - self.last_light > limit:  # the board is fine but its light sensor isn't
            await self.tasks.ensure("offline:light", "Check the light sensor wiring",
                                    watering.recreate_after_hours,
                                    description=f"No light reading for {limit / 60:.0f} minutes, but the "
                                                "plant cam is online. Missing light counts as darkness, "
                                                "so the grow lights may run longer than needed.")
        if now - self.last_plug_ok > limit and not self.calibrating():
            await self.tasks.ensure("offline:plug", "Grow light plug offline",
                                    watering.recreate_after_hours)

    # --- daily review ---

    async def check_review(self):
        now = datetime.now(self.sunlight.tz)
        review = self.cfg.review
        if not review.time <= now.time() < review.latest:
            return
        day = now.date().isoformat()
        if not self.db.has_review(day):
            await self.do_review(now)
        await self.file_review_tasks(day)

    async def do_review(self, now: datetime):
        day, review = now.date().isoformat(), self.cfg.review
        path = self.data_dir / "photos" / f"{day}.jpg"
        photo = await self.cam.take_photo(review.flash_brightness_percent, self.dry_run)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(photo)
        log.info("Saved photo %s", path)
        conditions = self.sunlight.conditions(time.time())
        small = shrink(photo)
        if self.dry_run:
            log.info("DRY RUN: would send a %d KB photo to %s with %s",
                     len(small) // 1024, review.model, conditions)
            result = {"summary": "dry run", "issues": [], "tasks": []}
        else:
            open_tasks = [content for _, content in self.db.open_tasks()]
            result = await review_photo(small, conditions, open_tasks, review.model,
                                        review.max_tasks_per_day)
            log.info("Review: %s", result)
        self.db.add_review(day, time.time(), str(path.relative_to(ROOT)), conditions, result)

    async def file_review_tasks(self, day):
        """Runs again each round until 'latest', so a Todoist outage doesn't lose tasks."""
        key = f"review:{day}"
        for content in self.db.review_tasks(day)[:self.cfg.review.max_tasks_per_day]:
            if not self.db.has_task(key, content):
                await self.tasks.ensure(key, content, fuzzy=True)
