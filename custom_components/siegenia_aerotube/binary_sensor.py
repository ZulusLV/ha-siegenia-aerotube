"""Binary sensors: problem (warnings), filter replacement, firmware update, paired units."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_FILTER_THRESHOLD, DEFAULT_FILTER_THRESHOLD
from .entity import AerotubeEntity


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data.coordinator
    entities: list[BinarySensorEntity] = [
        AerotubeProblem(coordinator, "problem"),
        FilterReplace(coordinator, "filter_replace"),
        FirmwareUpdate(coordinator, "firmware_update"),
    ]
    for dev in (coordinator.params.get("externaldevices") or {}).get("devices", []):
        if dev.get("serialnr"):
            entities.append(PairedOnline(coordinator, dev["serialnr"], dev.get("name") or dev["serialnr"]))
    async_add_entities(entities)


class AerotubeProblem(AerotubeEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self) -> bool | None:
        warnings = self.params.get("warnings")
        return None if warnings is None else bool(warnings)


class FilterReplace(AerotubeEntity, BinarySensorEntity):
    """On when the filter's remaining term drops to the threshold set under Configure."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "filter_replace"

    @property
    def _threshold(self) -> int:
        return self.coordinator.config_entry.options.get(CONF_FILTER_THRESHOLD, DEFAULT_FILTER_THRESHOLD)

    @property
    def is_on(self) -> bool | None:
        remaining = (self.coordinator.data or {}).get("details", {}).get("airfilterremainingterm")
        if not isinstance(remaining, (int, float)):
            return None
        return remaining <= self._threshold

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"threshold": self._threshold}


class FirmwareUpdate(AerotubeEntity, BinarySensorEntity):
    """Reports the unit's own firmware_update flag. Updating is done in the Siegenia app."""

    _attr_device_class = BinarySensorDeviceClass.UPDATE
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "firmware_update"

    @property
    def is_on(self) -> bool | None:
        value = self.params.get("firmware_update")
        if value is None:
            return None
        return bool(value)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"raw_value": self.params.get("firmware_update")}


class PairedOnline(AerotubeEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "paired_online"

    def __init__(self, coordinator, serial: str, name: str) -> None:
        super().__init__(coordinator, f"paired_{serial}_online")
        self._serial = serial
        self._attr_translation_placeholders = {"name": f"{name} {serial}"}

    def _dev(self) -> dict[str, Any] | None:
        for dev in (self.params.get("externaldevices") or {}).get("devices", []):
            if dev.get("serialnr") == self._serial:
                return dev
        return None

    @property
    def is_on(self) -> bool | None:
        dev = self._dev()
        return None if dev is None else bool(dev.get("online"))

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        dev = self._dev()
        if not dev:
            return None
        # never expose the paired unit's password
        return {k: v for k, v in dev.items() if k != "password"}
