"""Air direction selects: fanmode, and the bath-control active/passive directions."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import FAN_MODES
from .entity import AerotubeEntity

DEVICE_TO_OPTION = FAN_MODES
OPTION_TO_DEVICE = {v: k for k, v in FAN_MODES.items()}

# (param key, translation key, entity category)
SELECTS = [
    ("fanmode", "fan_mode", None),
    ("bathcontrolmodeactive", "bath_mode_active", EntityCategory.CONFIG),
    ("bathcontrolmodepassive", "bath_mode_passive", EntityCategory.CONFIG),
]


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        AerotubeModeSelect(coordinator, key, tkey, cat)
        for key, tkey, cat in SELECTS
        if key in coordinator.params
    )


class AerotubeModeSelect(AerotubeEntity, SelectEntity):
    def __init__(self, coordinator, key: str, translation_key: str, category) -> None:
        super().__init__(coordinator, key)
        self._key = key
        self._attr_translation_key = translation_key
        self._attr_entity_category = category

    @property
    def options(self) -> list[str]:
        opts = list(OPTION_TO_DEVICE)
        raw = self.params.get(self._key)
        # Unknown value from the device: expose it as-is instead of failing.
        if raw is not None and raw not in DEVICE_TO_OPTION and raw not in opts:
            opts.append(raw)
        return opts

    @property
    def current_option(self) -> str | None:
        raw = self.params.get(self._key)
        return DEVICE_TO_OPTION.get(raw, raw)

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set_params({self._key: OPTION_TO_DEVICE.get(option, option)})
