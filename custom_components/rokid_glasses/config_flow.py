"""Config and options flow for the Rokid Glasses integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    CONF_ENTITIES,
    CONF_STYLE,
    CONF_TITLE,
    CONTROL_DOMAINS,
    DEFAULT_STYLE,
    DEFAULT_TITLE,
    DOMAIN,
    STYLE_OPTIONS,
)

READ_ONLY_DOMAINS = ("sensor", "binary_sensor")


async def async_default_entities(hass: HomeAssistant) -> list[str]:
    """Prefer the entities already exposed to Assist, fall back to everything controllable."""
    try:
        from homeassistant.components.homeassistant.exposed_entities import (  # noqa: PLC0415
            async_get_exposed_entities,
        )

        exposed = async_get_exposed_entities(hass)
        entity_ids = sorted(
            entity_id
            for entity_id, config in exposed.items()
            if isinstance(config, dict) and config.get("should_expose")
        )
        if entity_ids:
            return entity_ids
    except Exception:  # noqa: BLE001 - the helper moved between releases
        pass

    keep = set(CONTROL_DOMAINS) | set(READ_ONLY_DOMAINS)
    return sorted(state.entity_id for state in hass.states.async_all() if state.domain in keep)


def _schema(hass: HomeAssistant, defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_ENTITIES, default=defaults.get(CONF_ENTITIES, [])
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    multiple=True,
                    domain=list(CONTROL_DOMAINS) + list(READ_ONLY_DOMAINS),
                )
            ),
            vol.Optional(
                CONF_TITLE, default=defaults.get(CONF_TITLE, DEFAULT_TITLE)
            ): selector.TextSelector(),
            vol.Optional(
                CONF_STYLE, default=defaults.get(CONF_STYLE, DEFAULT_STYLE)
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=STYLE_OPTIONS,
                    mode=selector.SelectSelectorMode.LIST,
                )
            ),
        }
    )


class RokidGlassesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the bridge once, then manage everything from the options."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is None:
            defaults = {
                CONF_ENTITIES: await async_default_entities(self.hass),
                CONF_TITLE: DEFAULT_TITLE,
                CONF_STYLE: DEFAULT_STYLE,
            }
            return self.async_show_form(step_id="user", data_schema=_schema(self.hass, defaults))

        return self.async_create_entry(title="乐奇眼镜", data={}, options=user_input)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return RokidGlassesOptionsFlow()


class RokidGlassesOptionsFlow(OptionsFlow):
    """Edit what the glasses may see and how it is shown."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        options = {**self.config_entry.data, **self.config_entry.options}
        defaults = {
            CONF_ENTITIES: options.get(CONF_ENTITIES) or await async_default_entities(self.hass),
            CONF_TITLE: options.get(CONF_TITLE, DEFAULT_TITLE),
            CONF_STYLE: options.get(CONF_STYLE, DEFAULT_STYLE),
        }
        return self.async_show_form(step_id="init", data_schema=_schema(self.hass, defaults))
