"""Diagnostics with secrets removed."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

# Anything that identifies the user's home or device. Diagnostics are often
# pasted into public GitHub issues.
TO_REDACT = {
    CONF_HOST, CONF_PASSWORD, CONF_USERNAME,
    "password", "token", "cn", "serialnr", "mac", "ip", "ipaddress", "ssid",
    "devicename", "devicelocation", "hostname", "wlan", "wifi",
}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry) -> dict[str, Any]:
    coordinator = entry.runtime_data.coordinator
    return async_redact_data(
        {"entry": dict(entry.data), "device": coordinator.device, "data": coordinator.data},
        TO_REDACT,
    )
