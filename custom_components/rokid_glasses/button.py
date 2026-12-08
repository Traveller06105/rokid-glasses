"""Button that mints a fresh pairing code."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .pairing import async_generate_code


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([PairingCodeButton(hass, entry)])


class PairingCodeButton(ButtonEntity):
    """Press to generate a 6-digit code for a new pair of glasses."""

    _attr_has_entity_name = True
    _attr_name = "生成配对码"
    _attr_icon = "mdi:qrcode"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self._attr_unique_id = f"{entry.entry_id}_pair_code"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="乐奇眼镜",
            manufacturer="Rokid",
            model="AIUI 桥接",
        )

    async def async_press(self) -> None:
        await async_generate_code(self.hass)
