"""Light math and scheduling. Pure functions: no clock, network or database."""

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from statistics import median, quantiles

MAX_GAP_SECONDS = 300  # a reading stands for at most this long if the next one is late


def integrate(samples, start: float, end: float, max_gap: float = MAX_GAP_SECONDS) -> float:
    """Sum value x seconds over [start, end]. samples: (timestamp, value), sorted."""
    total = 0.0
    for i, (ts, value) in enumerate(samples):
        next_ts = samples[i + 1][0] if i + 1 < len(samples) else end
        lo, hi = max(ts, start), min(next_ts, ts + max_gap, end)
        if hi > lo:
            total += value * (hi - lo)
    return total


def dli(lux_samples, ppfd_per_lux: float, start: float, end: float) -> float:
    """Daily light integral in mol/m2 from lux readings."""
    return integrate(lux_samples, start, end) * ppfd_per_lux / 1e6


def sun_times(day: date, lat: float, lon: float) -> tuple[datetime, datetime]:
    """Sunrise and sunset in UTC (NOAA approximation, good to a couple of minutes)."""
    g = 2 * math.pi / 365 * (day.timetuple().tm_yday - 1)
    eq_time = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                        - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g)
            - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
            - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    phi = math.radians(lat)
    hour_angle = math.degrees(math.acos(
        math.cos(math.radians(90.833)) / (math.cos(phi) * math.cos(decl))
        - math.tan(phi) * math.tan(decl)))
    midnight = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    return (midnight + timedelta(minutes=720 - 4 * (lon + hour_angle) - eq_time),
            midnight + timedelta(minutes=720 - 4 * (lon - hour_angle) - eq_time))


def estimate_sun_to_come(so_far: float, history, recent_ppfd: float,
                         seconds_to_sunset: float) -> float:
    """Conservative estimate of the sun DLI still to come today.

    history: (DLI before this time of day, DLI after it) for recent days.
    With 3+ days: the lower quartile of what came after this time, scaled down
    if today has been darker than usual. Otherwise: half the current light
    level held until sunset.
    """
    if seconds_to_sunset <= 0:
        return 0.0
    if len(history) < 3:
        return recent_ppfd * seconds_to_sunset * 0.5 / 1e6
    estimate = quantiles([after for _, after in history], n=4, method="inclusive")[0]
    usual = median(before for before, _ in history)
    if usual > 0.3:  # too little morning light to compare before that
        estimate *= min(1.0, so_far / usual)
    return estimate


@dataclass(frozen=True)
class Plan:
    start: datetime | None  # None: lights stay off
    end: datetime
    reason: str

    def wants_on(self, now: datetime) -> bool:
        return self.start is not None and self.start <= now < self.end


def plan_lights(now: datetime, *, sunrise: datetime, first_led_on: datetime | None,
                dli_so_far: float, sun_to_come: float, currently_on: bool, cfg) -> Plan:
    """Latest lights-on time that covers today's shortfall by the end of the window.

    cfg is the `lights` section of the config. `now` must be in local time.
    """
    def at(t):
        return datetime.combine(now.date(), t, tzinfo=now.tzinfo)

    # Add the hours in UTC: local-time arithmetic is an hour off on DST days.
    max_light = timedelta(hours=cfg.max_light_hours)
    light_day_start = min(sunrise, first_led_on) if first_led_on else sunrise
    day_limit = (light_day_start.astimezone(timezone.utc) + max_light).astimezone(now.tzinfo)
    open_, end = at(cfg.window_start), min(at(cfg.window_end), day_limit)

    if cfg.led_lux_at_canopy is None:
        start, end = max(open_, at(cfg.fallback_start)), min(end, at(cfg.fallback_end))
        reason = "LED not calibrated: fixed schedule"
    else:
        shortfall = cfg.target_dli - dli_so_far - sun_to_come
        reason = (f"DLI so far {dli_so_far:.2f} + sun to come {sun_to_come:.2f}, "
                  f"target {cfg.target_dli}")
        if shortfall <= 0:
            return Plan(None, end, reason + ": no lights needed")
        led_ppfd = cfg.led_lux_at_canopy * cfg.led_ppfd_per_lux
        needed = timedelta(seconds=min(shortfall * 1e6 / led_ppfd, 86400))
        reason += f": short {shortfall:.2f}, needs {needed.total_seconds() / 3600:.1f} h of LED"
        start = max(open_, end - needed)
        if currently_on and now < start <= now + timedelta(minutes=cfg.stay_on_minutes):
            start = now

    if start < light_day_start:  # lights would start the light day before sunrise
        end = min(end, start + max_light)
    end = end.replace(second=0, microsecond=0)  # round down so the cap is never overrun
    if start >= end:
        return Plan(None, end, reason + f"; no time left before {end:%H:%M}")
    return Plan(start, end, reason)
