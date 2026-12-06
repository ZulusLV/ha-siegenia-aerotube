"""Fan entity: on/off, speed (fanpower 0-100 %), presets auto/manual."""
from __future__ import annotations

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import AerotubeEntity

PRESET_AUTO = "auto"
PRESET_MANUAL = "manual"


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([AerotubeFan(entry.runtime_data.coordinator, "fan")])


class AerotubeFan(AerotubeEntity, FanEntity):
    _attr_name = None  # use the device name
    _attr_translation_key = "aerotube"
    _attr_preset_modes = [PRESET_AUTO, PRESET_MANUAL]
    _attr_supported_features = (
        FanEntityFeature.SET_SPEED
        | FanEntityFeature.PRESET_MODE
        | FanEntityFeature.TURN_ON
        | FanEntityFeature.TURN_OFF
    )

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.active

    @property
    def percentage(self) -> int | None:
        # HA convention: a fan that is off reports 0 %, not its last speed.
        if self.coordinator.active is False:
            return 0
        return self.params.get("fanpower")

    @property
    def preset_mode(self) -> str | None:
        auto = self.params.get("automode")
        if auto is None:
            return None
        return PRESET_AUTO if auto else PRESET_MANUAL

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        p = self.params
        return {
            "fan_mode": p.get("fanmode"),
            "paired_mirror": p.get("fanmirror"),
            "max_fan_power": p.get("maxfanpower"),
        }

    async def async_set_percentage(self, percentage: int) -> None:
        if percentage == 0:
            await self.async_turn_off()
            return
        # A manual speed only sticks when auto mode is off.
        params: dict[str, Any] = {"fanpower": int(percentage), "automode": False}
        if not self.coordinator.active:
            params["devicestate"] = {"deviceactive": True}
        await self.coordinator.async_set_params(params)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        params: dict[str, Any] = {"automode": preset_mode == PRESET_AUTO}
        if not self.coordinator.active:
            params["devicestate"] = {"deviceactive": True}
        await self.coordinator.async_set_params(params)

    async def async_turn_on(
        self, percentage: int | None = None, preset_mode: str | None = None, **kwargs: Any
    ) -> None:
        if preset_mode:
            await self.async_set_preset_mode(preset_mode)
        elif percentage:
            await self.async_set_percentage(percentage)
        else:
            await self.coordinator.async_set_params({"devicestate": {"deviceactive": True}})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_params({"devicestate": {"deviceactive": False}})
