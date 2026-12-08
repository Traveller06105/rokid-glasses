"""The Rokid Glasses bridge integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall

from .const import DOMAIN
from .http_api import ActionView, PairView, PanelView, PingView
from .pairing import async_generate_code
from .store import GlassesStore

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register storage, HTTP views and the pairing service once."""
    store = GlassesStore(hass)
    await store.async_load()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN]["store"] = store
    hass.data[DOMAIN]["entries"] = set()

    hass.http.register_view(PairView(hass, store))
    hass.http.register_view(PanelView(hass, store))
    hass.http.register_view(ActionView(hass, store))
    hass.http.register_view(PingView(hass, store))

    async def _handle_generate(call: ServiceCall) -> None:
        await async_generate_code(hass, call.data.get("agent") or "家里")

    hass.services.async_register(DOMAIN, "generate_pairing_code", _handle_generate)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Forward to the platforms and greet the user with a pairing code."""
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN].setdefault("entries", set()).add(entry.entry_id)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))

    if not hass.data[DOMAIN].get("store").devices:
        await async_generate_code(hass)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the platforms and forget the entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN]["entries"].discard(entry.entry_id)
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
