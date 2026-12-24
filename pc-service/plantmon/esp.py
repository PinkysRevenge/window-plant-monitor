"""ESP32-CAM: sensor stream and flash over the ESPHome API, photos over HTTP."""

import asyncio
import io
import logging
import math
import urllib.request
from pathlib import Path

import aioesphomeapi
import yaml
from PIL import Image

log = logging.getLogger(__name__)


def make_upright(raw_jpeg: bytes) -> bytes:
    """The board is mounted sideways: turn the photo 90 degrees counterclockwise."""
    with Image.open(io.BytesIO(raw_jpeg)) as img:
        out = io.BytesIO()
        img.transpose(Image.Transpose.ROTATE_90).save(out, format="JPEG", quality=92)
    return out.getvalue()


def shrink(jpeg: bytes, long_side: int = 1024) -> bytes:
    with Image.open(io.BytesIO(jpeg)) as img:
        img.thumbnail((long_side, long_side))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=88)
    return out.getvalue()


class PlantCam:
    """Keeps a connection open and calls on_reading(entity_name, value) for each reading."""

    def __init__(self, cfg, on_reading):
        self.cfg = cfg.esp32
        self.on_reading = on_reading
        self.names = {}
        self.flash_key = None
        with open(Path(self.cfg.secrets_file).expanduser(), encoding="utf-8") as f:
            key = yaml.safe_load(f)["api_key"]
        self.client = aioesphomeapi.APIClient(self.cfg.host, self.cfg.port, None, noise_psk=key)
        self.reconnect = aioesphomeapi.ReconnectLogic(
            client=self.client, on_connect=self._connected, on_disconnect=self._disconnected,
            on_connect_error=self._connect_error, name=self.cfg.host.removesuffix(".local"))

    async def start(self):
        await self.reconnect.start()

    async def stop(self):
        await self.reconnect.stop()
        await self.client.disconnect()

    async def _connected(self):
        entities, _ = await self.client.list_entities_services()
        self.names = {e.key: e.name for e in entities if isinstance(e, aioesphomeapi.SensorInfo)}
        self.flash_key = next((e.key for e in entities if isinstance(e, aioesphomeapi.LightInfo)
                               and e.name == self.cfg.flash_entity), None)
        if self.cfg.light_entity not in self.names.values():
            log.error("The ESP32 has no sensor named %r", self.cfg.light_entity)
        self.client.subscribe_states(self._state)
        log.info("Connected to %s (%d sensors)", self.cfg.host, len(self.names))

    async def _disconnected(self, expected):
        log.warning("Disconnected from %s, will reconnect", self.cfg.host)

    async def _connect_error(self, err):
        log.warning("Can't connect to %s: %s", self.cfg.host, err)

    def _state(self, state):
        if (isinstance(state, aioesphomeapi.SensorState) and state.key in self.names
                and not state.missing_state and math.isfinite(state.state)):
            self.on_reading(self.names[state.key], state.state)

    async def take_photo(self, flash_percent: float, dry_run: bool) -> bytes:
        """Return an upright full-size JPEG, with the flash on if flash_percent > 0."""
        use_flash = flash_percent > 0
        if use_flash and dry_run:
            log.info("DRY RUN: would turn the flash on at %s%% for the photo", flash_percent)
            use_flash = False
        if use_flash and self.flash_key is None:
            raise ConnectionError("the ESP32 is not connected, can't use the flash")
        try:
            if use_flash:
                self.client.light_command(self.flash_key, state=True, brightness=flash_percent / 100)
                await asyncio.sleep(2)
            # The first frame can be a buffered old one, so take two and keep the second.
            await asyncio.to_thread(self._fetch)
            return make_upright(await asyncio.to_thread(self._fetch))
        finally:
            if use_flash:
                self.client.light_command(self.flash_key, state=False)

    def _fetch(self) -> bytes:
        with urllib.request.urlopen(self.cfg.snapshot_url, timeout=20) as response:
            return response.read()
