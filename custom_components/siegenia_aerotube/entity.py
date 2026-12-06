"""Base entity."""
from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEVICE_TYPES, DOMAIN, MANUFACTURER
from .coordinator import AerotubeCoordinator


def get_path(data: dict[str, Any], path: str) -> Any:
    """get_path(params, "airbase.humidity.indoor")"""
    cur: Any = data
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


class AerotubeEntity(CoordinatorEntity[AerotubeCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: AerotubeCoordinator, key: str) -> None:
        super().__init__(coordinator)
        dev = coordinator.device
        serial = dev["serialnr"]
        self._attr_unique_id = f"{serial}_{key}"
        details = (coordinator.data or {}).get("details", {})
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial)},
            manufacturer=MANUFACTURER,
            model=DEVICE_TYPES.get(dev.get("type"), f"type {dev.get('type')}"),
            name=dev.get("devicename") or f"AEROTUBE {serial}",
            serial_number=serial,
            sw_version=dev.get("softwareversion"),
            hw_version=dev.get("hardwareversion"),
            suggested_area=dev.get("devicelocation") or None,
            connections={("mac", details["mac"])} if details.get("mac") else set(),
            configuration_url=f"https://{coordinator.config_entry.data['host']}/",
        )

    @property
    def params(self) -> dict[str, Any]:
        return self.coordinator.params
