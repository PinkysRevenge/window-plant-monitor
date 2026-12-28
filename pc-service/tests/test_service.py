import asyncio
import io
import shutil
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from PIL import Image

from plantmon import plug as plug_module
from plantmon import service as service_module
from plantmon.config import load_config, save_value
from plantmon.db import Database
from plantmon.esp import make_upright, shrink
from plantmon.light import Plan
from plantmon.plug import GrowLightPlug, PlugError
from plantmon.service import Service, dry_minutes, ignored_entity
from plantmon.todoist import TaskManager, similar

CONFIG = Path(__file__).resolve().parent.parent / "config.yaml"
TZ = ZoneInfo("America/Denver")


class FakeTodoist:
    token = "test"

    def __init__(self, **tasks):
        self.tasks, self.created, self.closed = dict(tasks), [], []
        self.descriptions = []

    async def list_open(self):
        return dict(self.tasks)

    async def create(self, content, description=""):
        self.descriptions.append(description)
        id_ = f"t{len(self.created)}"
        self.created.append(content)
        self.tasks[id_] = content
        return id_

    async def close(self, id_):
        self.closed.append(self.tasks.pop(id_))


class FakePlug:
    device = object()

    def __init__(self, on=False):
        self.on, self.switched = on, []

    async def is_on(self):
        return self.on

    async def switch(self, on):
        self.on = on
        self.switched.append(on)


@pytest.fixture
def make_service(monkeypatch, tmp_path):
    monkeypatch.setattr(service_module, "PlantCam", lambda cfg, cb: None)

    def make(dry_run=False):
        service = Service(load_config(CONFIG), Database(":memory:"), dry_run)
        service.cfg.enabled_pots = [1]
        service.tasks.client = FakeTodoist()
        service.plug = FakePlug()
        return service
    return make


def fill(db, entity, value, minutes, now=None):
    now = now or time.time()
    for m in range(minutes, -1, -1):
        db.add_reading(now - m * 60, entity, value)


# --- photo ---

def test_photo_is_rotated_counterclockwise():
    img = Image.new("RGB", (160, 120), "white")
    img.paste("red", (128, 0, 160, 32))  # top right in the raw photo
    raw = io.BytesIO()
    img.save(raw, "JPEG")
    upright = Image.open(io.BytesIO(make_upright(raw.getvalue())))
    assert upright.size == (120, 160)
    r, g, _ = upright.getpixel((8, 8))   # top left once upright
    assert r > 200 and g < 60


def test_shrink_to_1024_long_side():
    raw = io.BytesIO()
    Image.new("RGB", (1200, 1600)).save(raw, "JPEG")
    assert Image.open(io.BytesIO(shrink(raw.getvalue()))).size == (768, 1024)


# --- config ---

def test_save_value_keeps_comments_and_other_lines(tmp_path):
    path = tmp_path / "config.yaml"
    shutil.copy(CONFIG, path)
    before = path.read_bytes().splitlines()
    save_value("led_lux_at_canopy", 18500, path)
    after = path.read_bytes().splitlines()
    changed = [(b, a) for b, a in zip(before, after, strict=True) if a != b]
    assert len(changed) == 1 and b"18500" in changed[0][1] and b"# filled in" in changed[0][1]
    assert load_config(path).lights.led_lux_at_canopy == 18500


def test_disabled_pots_are_ignored():
    cfg = load_config(CONFIG)
    cfg.enabled_pots = [1]
    assert not ignored_entity("Pot 1 Moisture", cfg)
    assert ignored_entity("Pot 2 Moisture", cfg) and ignored_entity("Pot 3 Probe Voltage", cfg)
    assert not ignored_entity("Plant Light", cfg)


# --- watering ---

def test_dry_minutes():
    now = 100000.0
    dry = [(now - m * 60, 20) for m in range(40, -1, -1)]
    assert dry_minutes(dry, 30, now) == 40
    assert dry_minutes(dry[:-10] + [(now - 540, 35)] + dry[-9:], 30, now) == 8  # a wet reading resets it
    assert dry_minutes(dry, 30, now + 3600) == 0      # stale data
    assert dry_minutes([(now, 20)], 30, now) == 0
    assert dry_minutes([(now - 7200, 20), (now, 20)], 30, now) == 0  # gap in the data


def test_refill_task_created_once_then_closed_on_recovery(make_service):
    service = make_service()
    fill(service.db, "Pot 1 Moisture", 20, 35)
    asyncio.run(service.check_tasks())
    asyncio.run(service.check_tasks())
    todoist = service.tasks.client
    assert todoist.created == ["Refill pot 1"]
    assert todoist.descriptions == ["Add 3 cups of water to fill the reservoir."]
    service.db.add_reading(time.time(), "Pot 1 Moisture", 38)  # not yet above 40
    asyncio.run(service.check_tasks())
    assert todoist.closed == []
    service.db.add_reading(time.time(), "Pot 1 Moisture", 45)
    asyncio.run(service.check_tasks())
    assert todoist.closed == ["Refill pot 1"]


def test_refill_waits_30_minutes_and_not_recreated_right_after_you_tick_it_off(make_service):
    service = make_service()
    fill(service.db, "Pot 1 Moisture", 20, 25)
    asyncio.run(service.check_tasks())
    assert service.tasks.client.created == []
    fill(service.db, "Pot 1 Moisture", 20, 35)
    asyncio.run(service.check_tasks())
    service.tasks.client.tasks.clear()  # ticked off in Todoist
    asyncio.run(service.check_tasks())
    assert service.tasks.client.created == ["Refill pot 1"]


def test_existing_open_task_is_not_duplicated_or_closed(make_service):
    service = make_service()
    service.tasks.client = FakeTodoist(mine="Refill pot 1")
    fill(service.db, "Pot 1 Moisture", 20, 35)
    asyncio.run(service.check_tasks())
    fill(service.db, "Pot 1 Moisture", 80, 0)
    asyncio.run(service.check_tasks())
    assert service.tasks.client.created == [] and service.tasks.client.closed == []


def test_offline_tasks(make_service):
    service = make_service()
    service.last_reading = service.last_plug_ok = time.time() - 31 * 60
    asyncio.run(service.check_tasks())
    asyncio.run(service.check_tasks())
    assert service.tasks.client.created == ["Plant cam offline", "Grow light plug offline"]


def test_light_sensor_failure_is_reported_while_the_cam_is_online(make_service):
    service = make_service()
    service.last_light = time.time() - 31 * 60
    service.on_reading("WiFi Signal", -60)  # other readings still arrive
    asyncio.run(service.check_tasks())
    asyncio.run(service.check_tasks())
    assert service.tasks.client.created == ["Check the light sensor wiring"]


def test_light_readings_keep_the_light_sensor_alert_away(make_service):
    service = make_service()
    service.last_light = time.time() - 31 * 60
    service.on_reading("Plant Light", 0.0)  # dark, but working
    asyncio.run(service.check_tasks())
    assert service.tasks.client.created == []


def test_lamp_light_after_dark_is_not_counted_as_sun(make_service):
    service = make_service()
    sun = service.sunlight
    day = datetime(2026, 12, 28, tzinfo=TZ)
    start = day.timestamp()
    rise, set_ = (t.timestamp() for t in sun.sun_times(day.date()))
    for minute in range(48 * 60):  # 1000 lux around the clock for two days
        service.db.add_reading(start + minute * 60, "Plant Light", 1000)
    one_day = 1000 * service.cfg.lights.sun_ppfd_per_lux * (set_ - rise) / 1e6
    assert sun.sun_dli(start, start + 86400) == pytest.approx(one_day, rel=0.01)
    assert sun.sun_dli(set_, start + 86400) == 0
    assert sun.sun_dli(start, start + 2 * 86400) == pytest.approx(2 * one_day, rel=0.01)


def test_similar_tasks():
    assert similar("Trim the yellow leaves", "trim yellow leaves.")
    assert not similar("Refill pot 1", "Thin the seedlings")
    db = Database(":memory:")
    client = FakeTodoist(a="Thin the seedlings in pot 1")
    manager = TaskManager(db, client, dry_run=False)
    assert not asyncio.run(manager.ensure("review:x", "Thin seedlings in pot 1", fuzzy=True))


# --- lights ---

def set_plan(service, on):
    now = datetime.now(TZ)
    end = datetime.combine(now.date(), datetime.max.time(), tzinfo=TZ)
    service.plan = Plan(now - timedelta(minutes=5) if on else None, end, "test")
    service.next_plan = time.time() + 600


def test_lights_follow_the_plan(make_service):
    service = make_service()
    set_plan(service, True)
    asyncio.run(service.control_lights())
    set_plan(service, False)
    asyncio.run(service.control_lights())
    assert service.plug.switched == [True, False]


def test_dry_run_changes_nothing(make_service):
    service = make_service(dry_run=True)
    set_plan(service, True)
    asyncio.run(service.control_lights())
    fill(service.db, "Pot 1 Moisture", 20, 35)
    asyncio.run(service.check_tasks())
    assert service.plug.switched == [] and service.tasks.client.created == []
    assert [c for _, c in service.db.open_tasks()] == ["Refill pot 1"]


def test_calibration_pauses_control_and_sunlight_logging(make_service):
    service = make_service()
    service.db.set_state("calibrating_until", time.time() + 60)
    set_plan(service, True)
    asyncio.run(service.control_lights())
    service.on_reading("Plant Light", 20000)
    assert service.plug.switched == [] and service.db.latest("Plant Light") is None


class FakeDevice:
    model, is_on = "HS103", False

    def __init__(self, alias):
        self.alias, self.switched = alias, False

    async def update(self): pass
    async def disconnect(self): pass
    async def turn_on(self): self.switched = self.is_on = True


def test_never_switches_a_plug_with_another_name(monkeypatch):
    tv = FakeDevice("Kitchen TV")

    async def single(host, credentials=None): return tv
    async def all_(credentials=None): return {"192.168.4.57": tv}
    monkeypatch.setattr(plug_module.Discover, "discover_single", single)
    monkeypatch.setattr(plug_module.Discover, "discover", all_)
    cfg = load_config(CONFIG)
    cfg.lights.plug_alias, cfg.lights.plug_host = "Grow Lights", "192.168.4.57"
    with pytest.raises(PlugError):
        asyncio.run(GrowLightPlug(cfg).switch(True))
    assert not tv.switched


# --- review ---

def test_review_files_at_most_two_tasks_and_skips_duplicates(make_service):
    service = make_service()
    service.tasks.client = FakeTodoist(a="Thin the seedlings")
    service.db.add_review("2026-12-24", 0, "x.jpg", {}, {
        "summary": "", "issues": [], "tasks": ["Thin the seedlings", "Remove dead leaf", "Third"]})
    asyncio.run(service.file_review_tasks("2026-12-24"))
    asyncio.run(service.file_review_tasks("2026-12-24"))
    assert service.tasks.client.created == ["Remove dead leaf"]
