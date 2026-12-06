"""Boolean params: automode, ecomode, ecotimer."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import AerotubeEntity

SWITCHES = [
    ("automode", "auto_mode", None),
    ("ecomode", "eco_mode", None),
    ("ecotimer", "eco_timer", EntityCategory.CONFIG),
]


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        AerotubeSwitch(coordinator, key, tkey, cat)
        for key, tkey, cat in SWITCHES
        if key in coordinator.params
    )


class AerotubeSwitch(AerotubeEntity, SwitchEntity):
    def __init__(self, coordinator, key: str, translation_key: str, category) -> None:
        super().__init__(coordinator, key)
        self._key = key
        self._attr_translation_key = translation_key
        self._attr_entity_category = category

    @property
    def is_on(self) -> bool | None:
        val = self.params.get(self._key)
        return None if val is None else bool(val)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_params({self._key: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_params({self._key: False})
