"""Polling coordinator for one AEROTUBE unit."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import SiegeniaAuthError, SiegeniaClient, SiegeniaError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

# getDeviceDetails (filter, operating hours) changes slowly
DETAILS_EVERY_N_POLLS = 40


def deep_merge(base: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, val in new.items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], val)
        else:
            out[key] = val
    return out


class AerotubeCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """data = {"params": {...}, "state": {...}, "details": {...}}"""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: SiegeniaClient,
        device: dict[str, Any],
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {device.get('devicename') or device.get('serialnr')}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.device = device
        self._polls = 0
        self._details: dict[str, Any] = {}
        client.add_push_listener(self._on_push)

    @property
    def params(self) -> dict[str, Any]:
        return (self.data or {}).get("params", {})

    @property
    def active(self) -> bool | None:
        return (self.data or {}).get("state", {}).get("deviceactive")

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            params = await self.client.get_params()
            state = await self.client.get_state()
            if self._polls % DETAILS_EVERY_N_POLLS == 0:
                self._details = await self.client.get_details()
            self._polls += 1
        except SiegeniaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SiegeniaError as err:
            raise UpdateFailed(str(err)) from err
        return {"params": params, "state": state, "details": self._details}

    @callback
    def _on_push(self, data: dict[str, Any]) -> None:
        if not self.data:
            return
        new = dict(self.data)
        new["params"] = deep_merge(self.data.get("params", {}), data)
        if isinstance(data.get("devicestate"), dict):
            new["state"] = deep_merge(self.data.get("state", {}), data["devicestate"])
        self.async_set_updated_data(new)

    async def async_set_params(self, params: dict[str, Any]) -> None:
        """Write params, apply optimistically, then re-read from the device."""
        try:
            await self.client.set_params(params)
        except SiegeniaError as err:
            raise HomeAssistantError(f"setDeviceParams {params} failed: {err}") from err
        if self.data:
            new = dict(self.data)
            new["params"] = deep_merge(self.data.get("params", {}), params)
            if isinstance(params.get("devicestate"), dict):
                new["state"] = deep_merge(self.data.get("state", {}), params["devicestate"])
            self.async_set_updated_data(new)
        await self.async_request_refresh()
