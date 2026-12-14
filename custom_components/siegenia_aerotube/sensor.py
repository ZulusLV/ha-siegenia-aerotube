"""Read-only sensors."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import FAN_MODES
from .entity import AerotubeEntity, get_path


@dataclass(frozen=True, kw_only=True)
class AerotubeSensorDescription(SensorEntityDescription):
    source: str = "params"  # "params" or "details"
    path: str = ""
    value_fn: Callable[[Any], Any] | None = None


SENSORS: tuple[AerotubeSensorDescription, ...] = (
    AerotubeSensorDescription(
        key="temperature",
        path="airbase.temperature.indoor",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    AerotubeSensorDescription(
        key="humidity",
        path="airbase.humidity.indoor",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    AerotubeSensorDescription(
        key="air_quality",
        translation_key="air_quality",
        path="airquality",
        state_class=SensorStateClass.MEASUREMENT,
        # 0 on units without the optional CO2 sensor
        entity_registry_enabled_default=False,
    ),
    AerotubeSensorDescription(
        key="fan_power",
        translation_key="fan_power",
        path="fanpower",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    AerotubeSensorDescription(
        key="max_fan_power",
        translation_key="max_fan_power",
        path="maxfanpower",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AerotubeSensorDescription(
        key="fan_mode_raw",
        translation_key="fan_mode_raw",
        path="fanmode",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    AerotubeSensorDescription(
        key="filter_remaining",
        translation_key="filter_remaining",
        source="details",
        path="airfilterremainingterm",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AerotubeSensorDescription(
        key="operating_hours",
        translation_key="operating_hours",
        source="details",
        path="operatinghours",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    # Read-only: writing these could not be verified on hardware (no CO2 option fitted,
    # no bath-control trigger), so they are shown but not offered as controls.
    AerotubeSensorDescription(
        key="co2_sensitivity",
        translation_key="co2_sensitivity",
        path="automode_co2sensity",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    AerotubeSensorDescription(
        key="bath_fan_power",
        translation_key="bath_fan_power",
        path="bathcontrolfanpower",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    AerotubeSensorDescription(
        key="bath_mode_active",
        translation_key="bath_mode_active",
        path="bathcontrolmodeactive",
        device_class=SensorDeviceClass.ENUM,
        options=list(FAN_MODES.values()),
        value_fn=FAN_MODES.get,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    AerotubeSensorDescription(
        key="bath_mode_passive",
        translation_key="bath_mode_passive",
        path="bathcontrolmodepassive",
        device_class=SensorDeviceClass.ENUM,
        options=list(FAN_MODES.values()),
        value_fn=FAN_MODES.get,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    AerotubeSensorDescription(
        key="warnings",
        translation_key="warnings",
        path="warnings",
        value_fn=lambda v: len(v) if isinstance(v, list) else None,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(AerotubeSensor(coordinator, desc) for desc in SENSORS)


class AerotubeSensor(AerotubeEntity, SensorEntity):
    entity_description: AerotubeSensorDescription

    def __init__(self, coordinator, description: AerotubeSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    def _raw(self) -> Any:
        d = self.entity_description
        return get_path((self.coordinator.data or {}).get(d.source, {}), d.path)

    @property
    def native_value(self) -> Any:
        raw = self._raw()
        fn = self.entity_description.value_fn
        return fn(raw) if fn else raw

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key == "warnings":
            return {"warnings": self._raw() or []}
        return None
