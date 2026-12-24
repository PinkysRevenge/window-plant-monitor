import math
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from plantmon.config import load_config
from plantmon.light import dli, estimate_sun_to_come, integrate, plan_lights, sun_times

TZ = ZoneInfo("America/Denver")
CONFIG = Path(__file__).resolve().parent.parent / "config.yaml"
WINTER = date(2026, 12, 24)


def lights(led_lux=20000):
    cfg = load_config(CONFIG).lights
    cfg.led_lux_at_canopy = led_lux
    return cfg


def local(day, hh, mm=0):
    return datetime.combine(day, time(hh, mm), tzinfo=TZ)


def sun(day):
    return [t.astimezone(TZ) for t in sun_times(day, 39.88, -105.06)]


# --- DLI math ---

def test_constant_light_dli():
    samples = [(t, 10000) for t in range(0, 36000, 60)]
    # 10,000 lux x 0.0185 = 185 umol/m2/s for 10 h = 6.66 mol
    assert dli(samples, 0.0185, 0, 36000) == pytest.approx(6.66)


def test_long_gaps_are_not_filled_in():
    assert integrate([(0, 100), (7200, 100)], 0, 7260) == 100 * (300 + 60)


def test_integration_is_clipped_to_the_range():
    assert integrate([(0, 10), (60, 20), (120, 30)], 30, 90) == 10 * 30 + 20 * 30


def test_sunrise_and_sunset_in_westminster():
    rise, set_ = sun(WINTER)
    assert abs(rise - local(WINTER, 7, 19)) < timedelta(minutes=4)
    assert abs(set_ - local(WINTER, 16, 40)) < timedelta(minutes=4)


def test_estimate_uses_low_quartile_and_scales_for_a_dark_day():
    history = [(2, 4), (2, 6), (2, 8), (2, 10), (2, 12)]
    assert estimate_sun_to_come(2, history, 0, 3600) == 6
    assert estimate_sun_to_come(1, history, 0, 3600) == 3
    assert estimate_sun_to_come(9, history, 0, 3600) == 6   # never scaled up
    assert estimate_sun_to_come(2, history, 0, -1) == 0     # after sunset


# --- Scheduling, simulated a minute at a time ---

def simulate(day, peak_lux, cfg, history_peaks=()):
    """West window: light ramps up to a mid-afternoon peak, then falls to 0 at sunset."""
    rise, set_ = sun(day)
    peak_at = rise + (set_ - rise) * 0.75

    def lux(t, peak):
        if not rise < t < set_:
            return 0.0
        x = (t - rise) / (peak_at - rise) if t < peak_at else (set_ - t) / (set_ - peak_at)
        return peak * math.sin(x * math.pi / 2) ** 2

    midnight = local(day, 0)
    minutes = [midnight + timedelta(minutes=m) for m in range(1440)]
    past = [[lux(t, p) * cfg.sun_ppfd_per_lux * 60 / 1e6 for t in minutes] for p in history_peaks]
    led_step = (cfg.led_lux_at_canopy or 0) * cfg.led_ppfd_per_lux * 60 / 1e6
    sun_dli = led_dli = 0.0
    on, on_times, plan = False, [], None
    for m, now in enumerate(minutes):
        if m % cfg.replan_minutes == 0:
            history = [(sum(d[:m]), sum(d[m:])) for d in past]
            to_come = estimate_sun_to_come(sun_dli, history, lux(now, peak_lux) * cfg.sun_ppfd_per_lux,
                                           (set_ - now).total_seconds())
            plan = plan_lights(now, sunrise=rise, first_led_on=on_times[0] if on_times else None,
                               dli_so_far=sun_dli + led_dli, sun_to_come=to_come,
                               currently_on=on, cfg=cfg)
        on = plan.wants_on(now)
        if on:
            on_times.append(now)
            led_dli += led_step
        sun_dli += lux(now, peak_lux) * cfg.sun_ppfd_per_lux * 60 / 1e6
    return sun_dli, led_dli, on_times


def assert_hard_limits(day, on_times):
    if not on_times:
        return
    rise, _ = sun(day)
    last_off = on_times[-1] + timedelta(minutes=1)
    assert on_times[0] >= local(day, 7) and last_off <= local(day, 20)
    assert last_off - min(rise, on_times[0]) <= timedelta(hours=13)


def test_sunny_day_needs_no_lights():
    sun_dli, led_dli, on_times = simulate(WINTER, 60000, lights(), [60000] * 5)
    assert sun_dli > 12
    assert on_times == []


def test_partly_sunny_day_tops_up_late_and_hits_target():
    sun_dli, led_dli, on_times = simulate(WINTER, 35000, lights(), [35000] * 5)
    assert 5 < sun_dli < 12
    assert sun_dli + led_dli == pytest.approx(12, abs=0.5)
    assert on_times[-1] == local(WINTER, 19, 59)
    # one unbroken run ending at 20:00
    assert on_times[-1] - on_times[0] == timedelta(minutes=len(on_times) - 1)
    assert_hard_limits(WINTER, on_times)


def test_cloudy_day_after_sunny_ones_runs_lights_longer():
    cfg = lights(30000)
    sun_dli, led_dli, on_times = simulate(WINTER, 3000, cfg, [60000] * 5)
    assert sun_dli < 1
    assert sun_dli + led_dli == pytest.approx(12, abs=1)
    assert on_times[-1] == local(WINTER, 19, 59)
    assert_hard_limits(WINTER, on_times)


def test_cloudy_day_with_no_history():
    sun_dli, led_dli, on_times = simulate(WINTER, 3000, lights(30000))
    assert sun_dli + led_dli == pytest.approx(12, abs=0.5)
    assert_hard_limits(WINTER, on_times)


def test_uncalibrated_led_uses_fixed_schedule():
    _, _, on_times = simulate(WINTER, 3000, lights(None))
    assert on_times[0] == local(WINTER, 16)
    assert on_times[-1] == local(WINTER, 19, 59)
    assert len(on_times) == 240


@pytest.mark.parametrize("led_lux", [None, 2000, 30000])
def test_hard_limits_hold_all_year(led_lux):
    for week in range(52):
        day = date(2027, 1, 3) + timedelta(weeks=week)  # Sundays: includes both DST changes
        _, _, on_times = simulate(day, 3000, lights(led_lux))
        assert_hard_limits(day, on_times)


def test_summer_lights_stop_13_hours_after_sunrise():
    day = date(2027, 6, 20)
    _, _, on_times = simulate(day, 3000, lights())
    rise, _ = sun(day)
    assert on_times[-1] < rise + timedelta(hours=13) < local(day, 19)


def test_lights_on_before_sunrise_start_the_13_hours():
    first = local(WINTER, 5)  # e.g. switched on by hand
    plan = plan_lights(local(WINTER, 17), sunrise=sun(WINTER)[0], first_led_on=first,
                       dli_so_far=0, sun_to_come=0, currently_on=True, cfg=lights())
    assert plan.end == local(WINTER, 18)
