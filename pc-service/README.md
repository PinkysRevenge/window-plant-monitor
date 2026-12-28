# PC service

Runs on the always-on Windows PC. It logs the ESP32-CAM's readings, tops up daylight with the grow
lights, creates Todoist tasks, and has Claude review one photo a day.

## Setup

In PowerShell, from this folder (Python 3.15):

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

### Environment variables

| Variable | What it's for |
|---|---|
| `KASA_USERNAME`, `KASA_PASSWORD` | Kasa account login (case-sensitive). Newer plugs need it even for local control. |
| `TODOIST_API_TOKEN` | Todoist > Settings > Integrations > Developer |
| `ANTHROPIC_API_KEY` | Claude Console (platform.claude.com) > API keys |

This asks for each one and saves it to your Windows account, then open a new PowerShell window:

```powershell
powershell -ExecutionPolicy Bypass -File .\set-secrets.ps1
```

The ESP32's `api_key` is read from the ESPHome secrets file at `esp32.secrets_file` in
[config.yaml](config.yaml). No secret is stored in this repo.

### Grow light plug

1. `.\.venv\Scripts\python -m plantmon find-plug` lists the Kasa plugs and their names.
2. Put the grow light's name in `config.yaml` as `plug_alias`.
3. Run `find-plug` again. It saves the plug's IP as `plug_host`. If the IP changes later, the
   service finds the plug again by name.

The service never switches a plug whose name doesn't match `plug_alias`.

**Also add an "off at 20:00, every day" schedule to the plug in the Kasa app.** The plug runs that
itself, so the lights still go off if the PC crashes or loses its network while they are on.

### Try it, then install it

```powershell
.\.venv\Scripts\python -m plantmon --dry-run run --minutes 5
```

A dry run reads the real devices but only logs what it would switch, create or send. It keeps its
data in `data/dry-run/`. To install the service, open PowerShell **as administrator** in this folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\install-task.ps1
```

It starts now and at every logon, and is started again within 5 minutes if it stops.
Add `-Remove` to uninstall. After changing an environment variable, sign out and back in.

## Calibrate the LEDs

Until this is done, the lights use a fixed 16:00 to 20:00 schedule and LED light is not counted in the DLI.

After dark, but before 20:00, hold the light sensor at soil level under the lights and run:

```powershell
.\.venv\Scripts\python -m plantmon calibrate-led
```

It takes 3 minutes, saves `led_lux_at_canopy` in `config.yaml`, and turns the lights off. A running
service leaves the lights alone meanwhile, doesn't count the readings as sunlight, and picks up the new
value within 10 minutes. When it isn't dark before 20:00, add `--allow-after-hours`.

## Check that it's working

```powershell
.\.venv\Scripts\python -m plantmon status
Get-Content .\logs\service.log -Tail 20 -Wait
```

`status` should show a light reading a minute or two old, recent contact with the grow lights, and
today's light plan. `review-now` takes and reviews a photo right away.

Data is in `data/plant.db` (SQLite). The `readings_local` and `plug_local` views show local times.
Photos are in `data/photos/`. Logs rotate daily and are kept for 30 days.

## How it decides

**Lights.** Every 10 minutes: shortfall = target DLI - light so far - sun still to come. The lights
come on as late as they can and still cover the shortfall by the end of the window. With weak LEDs or a
dark day that can mean a morning start.

- *Sunlight* only counts readings between sunrise and sunset, so room lights in the evening are ignored.
- *Sun still to come* is a low estimate. With 3 or more days of history it is the lower quartile of
  what recent days brought after this time, scaled down if today is darker than usual. Before that, it is
  half the current light level held until sunset.
- *Off time* is 20:00, or 13 hours after sunrise if that is earlier (most days from mid-February to
  early October, and most of November). Lights switched on by hand before sunrise start the 13 hours early. In summer the sun alone
  exceeds 13 hours, which the service can't prevent.
- Switching the plug by hand doesn't last: the service puts it back within a minute.

**Refill tasks.** Created after 30 minutes below 30%, closed above 40%. The description says how much
water to add (`reservoir_cups`). If you tick one off yourself, it
isn't created again for 12 hours, because the soil takes time to wick. Only tasks the service created are
closed.

**Offline tasks.** Created after 30 minutes without any reading, without a light reading while the plant
cam is still online ("Check the light sensor wiring"), or without contact with the plug. Tick them off
yourself.

**Daily review.** At 12:30, or up to 15:00 if the PC was off or something failed. The photo goes to the
Claude API; at most 2 tasks a day come back, minus any that resemble an open task.

## Tests

```powershell
.\.venv\Scripts\python -m pytest
```
