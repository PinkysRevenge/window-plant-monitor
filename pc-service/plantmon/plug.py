"""The grow lights' Kasa smart plug, controlled over the LAN only."""

import logging
import os

from kasa import Credentials, Discover, KasaException

from .config import save_value

log = logging.getLogger(__name__)


class PlugError(Exception):
    """The plug can't be reached, or isn't the one named in the config."""


def credentials():
    user, password = os.environ.get("KASA_USERNAME"), os.environ.get("KASA_PASSWORD")
    return Credentials(user, password) if user and password else None


async def discover() -> list[tuple[str, str, str | None]]:
    """(ip, model, alias) of every Kasa device; alias is None if the login was refused."""
    found = []
    for ip, device in (await Discover.discover(credentials=credentials())).items():
        try:
            await device.update()
            found.append((ip, device.model, device.alias))
        except (KasaException, OSError, TimeoutError) as err:
            log.debug("%s: %s", ip, err)
            found.append((ip, device.model, None))
        finally:
            await device.disconnect()
    return found


class GrowLightPlug:
    """Never switches a plug whose alias differs from lights.plug_alias."""

    def __init__(self, cfg):
        self.cfg = cfg.lights
        self.device = None

    async def _connect(self):
        alias = self.cfg.plug_alias
        if not alias:
            raise PlugError("lights.plug_alias is not set in config.yaml; run: plantmon find-plug")
        if self.cfg.plug_host and await self._try_host(self.cfg.plug_host):
            return
        matches = [ip for ip, _, name in await discover() if name == alias]
        if len(matches) != 1:
            raise PlugError(f"found {len(matches)} plugs named {alias!r}, need exactly one "
                            "(check the alias, KASA_USERNAME and KASA_PASSWORD)")
        if not await self._try_host(matches[0]):
            raise PlugError(f"lost the plug at {matches[0]} right after finding it")
        save_value("plug_host", matches[0])
        self.cfg.plug_host = matches[0]
        log.info("Found plug %r at %s, saved to config.yaml", alias, matches[0])

    async def _try_host(self, host) -> bool:
        device = None
        try:
            device = await Discover.discover_single(host, credentials=credentials())
            if device is None:
                return False
            await device.update()
            if device.alias == self.cfg.plug_alias:
                self.device = device
                return True
            log.warning("The plug at %s is %r, not %r", host, device.alias, self.cfg.plug_alias)
        except (KasaException, OSError, TimeoutError) as err:
            log.warning("No usable plug at %s: %s", host, err)
        if device is not None:
            await device.disconnect()
        return False

    async def is_on(self) -> bool:
        try:
            if self.device is None:
                await self._connect()
            else:
                await self.device.update()
                if self.device.alias != self.cfg.plug_alias:
                    raise PlugError(f"the plug is now named {self.device.alias!r}")
            return self.device.is_on
        except (KasaException, OSError, TimeoutError) as err:
            await self.close()
            raise PlugError(str(err)) from err
        except PlugError:
            await self.close()
            raise

    async def switch(self, on: bool) -> None:
        """Switch, then read back to confirm."""
        await self.is_on()  # connects if needed and re-checks the alias
        try:
            await (self.device.turn_on() if on else self.device.turn_off())
        except (KasaException, OSError, TimeoutError) as err:
            await self.close()
            raise PlugError(str(err)) from err
        if await self.is_on() != on:
            raise PlugError(f"the plug did not switch {'on' if on else 'off'}")

    async def close(self):
        device, self.device = self.device, None
        if device is not None:
            try:
                await device.disconnect()
            except (KasaException, OSError, TimeoutError):
                pass
