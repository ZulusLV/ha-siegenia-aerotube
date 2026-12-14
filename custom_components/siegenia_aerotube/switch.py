"""Boolean params: automode, ecomode, ecotimer."""
from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import SiegeniaError
from .entity import AerotubeEntity

SWITCHES = [
    ("automode", "auto_mode", None),
    ("ecomode", "eco_mode", None),
    ("ecotimer", "eco_timer", EntityCategory.CONFIG),
]


STEPS_PER_DAY = 96  # the unit stores times as 15-minute steps from midnight


def eco_window_active(params: dict[str, Any]) -> bool:
    """True if the unit's own clock is inside the eco timer window (may span midnight)."""
    clock = params.get("clock") or {}
    start, end = params.get("ecomode_start"), params.get("ecomode_end")
    if not all(isinstance(v, int) for v in (clock.get("hour"), clock.get("minute"), start, end)):
        return False
    now = (clock["hour"] * 60 + clock["minute"]) // 15
    start, end = start % STEPS_PER_DAY, end % STEPS_PER_DAY
    if start == end:
        return False
    if start < end:
        return start <= now < end
    return now >= start or now < end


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
        params = self.params
        if self._key == "ecomode":
            if params.get("ecotimer") and eco_window_active(params):
                # The unit switches eco mode straight back on while its timer window runs.
                raise HomeAssistantError(
                    "The eco timer keeps eco mode on until its end time. "
                    "Switch the Eco timer off to end eco mode now."
                )
            await self._end_eco_mode()
            return
        await self.coordinator.async_set_params({self._key: False})
        # During the timer window the unit has switched eco mode on itself, and switching
        # the timer off leaves that cap in place. End it too. Outside the window a
        # manually set eco mode is left alone.
        if self._key == "ecotimer" and params.get("ecomode") and eco_window_active(params):
            await self._end_eco_mode()

    async def _end_eco_mode(self) -> None:
        """Switch eco mode off and let the speed recover.

        The firmware only re-evaluates the speed when a mode starts, so after eco mode
        ends the fan keeps the eco speed. Restarting auto mode (verified on hardware)
        brings it back to the normal auto speed.
        """
        try:
            await self.coordinator.client.set_params({"ecomode": False})
            if self.params.get("automode"):
                await self.coordinator.client.set_params({"automode": False})
                await asyncio.sleep(0.5)
        except SiegeniaError as err:
            raise HomeAssistantError(f"Could not end eco mode: {err}") from err
        if self.params.get("automode"):
            await self.coordinator.async_set_params({"automode": True})
        else:
            await self.coordinator.async_request_refresh()
