"""Sensor exposing how many glasses are paired, plus their last-seen state."""

from __future__ import annotations

import time
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([PairedGlassesSensor(hass, entry)])


def _humanise(seconds: float) -> str:
    if seconds < 60:
        return "刚刚"
    if seconds < 3600:
        return f"{int(seconds // 60)} 分钟前"
    if seconds < 86400:
        return f"{int(seconds // 3600)} 小时前"
    return f"{int(seconds // 86400)} 天前"


class PairedGlassesSensor(SensorEntity):
    """状态 = 已配对的数量，属性列出每一副。"""

    _attr_has_entity_name = True
    _attr_name = "已配对眼镜"
    _attr_icon = "mdi:glasses"
    _attr_native_unit_of_measurement = "副"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self._attr_unique_id = f"{entry.entry_id}_paired"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="乐奇眼镜",
            manufacturer="Rokid",
            model="AIUI 桥接",
        )
        self._unsub = None

    async def async_added_to_hass(self) -> None:
        store = self.hass.data[DOMAIN]["store"]
        self._unsub = store.async_add_listener(self._handle_update)

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @property
    def _store(self):
        return self.hass.data[DOMAIN]["store"]

    @property
    def native_value(self) -> int:
        return len(self._store.devices)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        now = time.time()
        for record in self._store.devices.values():
            age = max(0.0, now - float(record.get("last_seen", 0)))
            parts = ["在线" if age < 120 else "离线", _humanise(age)]
            if record.get("battery") is not None:
                parts.insert(1, f"电量 {record['battery']}%")
            result[record.get("name") or record["id"]] = " · ".join(parts)
        return result
