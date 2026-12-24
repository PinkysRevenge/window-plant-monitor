"""Loads config.yaml, and writes back the two values the service discovers."""

import re
from datetime import time
from pathlib import Path
from types import SimpleNamespace

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"


def _namespace(value):
    if isinstance(value, dict) and all(isinstance(k, str) for k in value):
        return SimpleNamespace(**{k: _namespace(v) for k, v in value.items()})
    return value


def parse_time(value) -> time:
    # YAML reads an unquoted 16:00 as the base-60 number 960, i.e. minutes.
    if isinstance(value, int):
        return time(value // 60, value % 60)
    return time.fromisoformat(value)


def load_config(path: Path = CONFIG_PATH) -> SimpleNamespace:
    cfg = _namespace(yaml.safe_load(path.read_text(encoding="utf-8")))
    lights, review = cfg.lights, cfg.review
    for name in ("window_start", "window_end", "fallback_start", "fallback_end"):
        setattr(lights, name, parse_time(getattr(lights, name)))
    review.time, review.latest = parse_time(review.time), parse_time(review.latest)
    if lights.window_start >= lights.window_end:
        raise ValueError("lights.window_start must be before window_end")
    if lights.led_lux_at_canopy is not None and not lights.led_lux_at_canopy > 0:
        raise ValueError("lights.led_lux_at_canopy must be a positive number or null")
    cfg.enabled_pots = [n for n, pot in cfg.pots.items() if pot["enabled"]]
    return cfg


def save_value(key: str, value, path: Path = CONFIG_PATH) -> None:
    """Replace one `key: value` line, keeping the rest of the file and its comments."""
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    pattern = re.compile(rf"^(\s*{re.escape(key)}:[ \t]*)[^#\r\n]*?([ \t]*#[^\r\n]*)?(?=\r?$)", re.M)
    text, count = pattern.subn(lambda m: f"{m[1]}{value}{m[2] or ''}", text)
    if count != 1:
        raise ValueError(f"expected one '{key}:' line in {path}, found {count}")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
