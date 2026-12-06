"""Siegenia AEROTUBE integration for Home Assistant."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SiegeniaAuthError, SiegeniaClient, SiegeniaError
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    PLATFORMS,
    SERVICE_SEND_COMMAND,
    SERVICE_SET_PARAMS,
)
from .coordinator import AerotubeCoordinator

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


@dataclass
class AerotubeData:
    client: SiegeniaClient
    coordinator: AerotubeCoordinator


type AerotubeConfigEntry = ConfigEntry[AerotubeData]


def _parse_json(value):
    if isinstance(value, dict):
        return value
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError) as err:
        raise vol.Invalid(f"not valid JSON: {err}") from err
    if not isinstance(parsed, dict):
        raise vol.Invalid("must be a JSON object")
    return parsed


SET_PARAMS_SCHEMA = vol.Schema(
    {
        vol.Optional("config_entry_id"): cv.string,
        vol.Required("params"): _parse_json,
    }
)
SEND_COMMAND_SCHEMA = vol.Schema(
    {
        vol.Optional("config_entry_id"): cv.string,
        vol.Required("command"): cv.string,
        vol.Optional("params"): _parse_json,
    }
)


async def async_setup(hass: HomeAssistant, config) -> bool:
    """Register raw services (useful to experiment with undocumented params)."""

    def _pick(call: ServiceCall) -> AerotubeData:
        entries = [
            e for e in hass.config_entries.async_loaded_entries(DOMAIN)
            if not call.data.get("config_entry_id") or e.entry_id == call.data["config_entry_id"]
        ]
        if len(entries) != 1:
            raise HomeAssistantError(
                "Specify config_entry_id: found %d matching AEROTUBE entries" % len(entries)
            )
        return entries[0].runtime_data

    async def set_params(call: ServiceCall) -> None:
        data = _pick(call)
        await data.coordinator.async_set_params(call.data["params"])

    async def send_command(call: ServiceCall) -> ServiceResponse:
        data = _pick(call)
        try:
            result = await data.client.request(call.data["command"], call.data.get("params"))
        except SiegeniaError as err:
            raise HomeAssistantError(str(err)) from err
        return {"result": result}

    hass.services.async_register(DOMAIN, SERVICE_SET_PARAMS, set_params, schema=SET_PARAMS_SCHEMA)
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_COMMAND,
        send_command,
        schema=SEND_COMMAND_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AerotubeConfigEntry) -> bool:
    client = SiegeniaClient(
        entry.data[CONF_HOST],
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
        async_get_clientsession(hass, verify_ssl=False),
    )
    try:
        device = await client.get_device()
    except SiegeniaAuthError as err:
        await client.close()
        raise ConfigEntryAuthFailed(str(err)) from err
    except SiegeniaError as err:
        await client.close()
        raise ConfigEntryNotReady(str(err)) from err

    coordinator = AerotubeCoordinator(
        hass,
        entry,
        client,
        device,
        entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
    )
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        # Don't leave a logged-in WebSocket open while HA retries the setup.
        await client.close()
        raise
    entry.runtime_data = AerotubeData(client, coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload_on_options))
    return True


async def _reload_on_options(hass: HomeAssistant, entry: AerotubeConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: AerotubeConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.client.close()
    return ok
