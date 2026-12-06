"""Numeric 0-100 % params (auto/eco max airflow, CO2 sensitivity, bath fan power)."""
from __future__ import annotations

import asyncio

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import AerotubeEntity

NUMBERS = [
    ("automode_maxairflow", "auto_max_airflow"),
    ("ecomode_maxairflow", "eco_max_airflow"),
    ("automode_co2sensity", "co2_sensitivity"),
    ("bathcontrolfanpower", "bath_fan_power"),
]

# setting -> the mode switch that must be re-applied for the setting to take effect
MODE_FOR_SETTING = {
    "automode_maxairflow": "automode",
    "automode_co2sensity": "automode",
    "ecomode_maxairflow": "ecomode",
}


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        AerotubeNumber(coordinator, key, tkey) for key, tkey in NUMBERS if key in coordinator.params
    )


class AerotubeNumber(AerotubeEntity, NumberEntity):
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, key: str, translation_key: str) -> None:
        super().__init__(coordinator, key)
        self._key = key
        self._attr_translation_key = translation_key

    @property
    def native_value(self) -> float | None:
        return self.params.get(self._key)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_params({self._key: int(value)})
        # The firmware only applies a mode's settings when that mode starts, so a new
        # max airflow is stored but ignored until the mode is toggled. Re-apply the
        # mode if it is currently active (same as switching it off and on by hand).
        mode = MODE_FOR_SETTING.get(self._key)
        if mode and self.params.get(mode):
            await self.coordinator.client.set_params({mode: False})
            await asyncio.sleep(0.5)
            await self.coordinator.async_set_params({mode: True})
