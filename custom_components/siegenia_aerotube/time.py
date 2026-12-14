"""Eco timer start and end times.

The unit stores them as 15-minute steps from midnight: 88 = 22:00, 40 = 10:00.
"""
from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import AerotubeEntity

STEP_MINUTES = 15
STEPS_PER_DAY = 24 * 60 // STEP_MINUTES  # 96

TIMES = [
    ("ecomode_start", "eco_timer_start"),
    ("ecomode_end", "eco_timer_end"),
]


def steps_to_time(steps: int) -> time:
    minutes = (int(steps) % STEPS_PER_DAY) * STEP_MINUTES
    return time(minutes // 60, minutes % 60)


def time_to_steps(value: time) -> int:
    if value.minute % STEP_MINUTES or value.second:
        raise HomeAssistantError(
            f"The unit only accepts times in {STEP_MINUTES}-minute steps (for example 22:00, 22:15, 22:30)."
        )
    return (value.hour * 60 + value.minute) // STEP_MINUTES


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        AerotubeTime(coordinator, key, tkey) for key, tkey in TIMES if key in coordinator.params
    )


class AerotubeTime(AerotubeEntity, TimeEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, key: str, translation_key: str) -> None:
        super().__init__(coordinator, key)
        self._key = key
        self._attr_translation_key = translation_key

    @property
    def native_value(self) -> time | None:
        raw = self.params.get(self._key)
        if not isinstance(raw, int):
            return None
        return steps_to_time(raw)

    async def async_set_value(self, value: time) -> None:
        await self.coordinator.async_set_params({self._key: time_to_steps(value)})
