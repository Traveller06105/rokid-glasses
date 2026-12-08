"""Build the panel payload that the glasses render."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, State

from .const import PANEL_VERSION, STATE_TEXT

GROUP_ORDER = [
    ("light", "灯"),
    ("switch", "开关"),
    ("climate", "空调"),
    ("cover", "窗帘"),
    ("scene", "场景"),
    ("media_player", "影音"),
    ("sensor", "读数"),
    ("other", "其他"),
]

GROUP_MAP = {
    "light": "light",
    "switch": "switch",
    "fan": "switch",
    "input_boolean": "switch",
    "humidifier": "switch",
    "climate": "climate",
    "cover": "cover",
    "scene": "scene",
    "script": "scene",
    "media_player": "media_player",
    "sensor": "sensor",
    "binary_sensor": "sensor",
}

ON_STATES = {"on", "open", "opening", "playing", "heat", "cool", "heat_cool", "auto", "dry", "fan_only", "cleaning"}

READ_ONLY_DOMAINS = {"sensor", "binary_sensor"}


def _state_text(state: State) -> str:
    domain = state.entity_id.split(".", 1)[0]
    raw = state.state
    unit = state.attributes.get("unit_of_measurement")
    if raw not in STATE_TEXT and raw not in ("off", "on"):
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return STATE_TEXT.get(raw, raw)
        text = f"{value:g}"
        return f"{text}{unit}" if unit else text
    text = STATE_TEXT.get(raw, raw)
    if domain == "light" and raw == "on":
        pct = state.attributes.get("brightness")
        if pct is not None:
            return f"开 · {round(pct / 255 * 100)}%"
    if domain == "climate" and state.attributes.get("current_temperature") is not None:
        return f"{text} · {state.attributes['current_temperature']}°C"
    return text


def _controls(state: State) -> list[str]:
    domain = state.entity_id.split(".", 1)[0]
    if domain in READ_ONLY_DOMAINS:
        return []
    if domain == "light":
        return ["toggle", "brightness"]
    if domain == "cover":
        return ["open", "close", "stop"]
    if domain == "climate":
        return ["toggle", "temperature"]
    if domain in ("scene", "script"):
        return ["run"]
    return ["toggle"]


def _attributes(state: State) -> dict[str, Any]:
    keys = (
        "brightness",
        "color_temp_kelvin",
        "current_temperature",
        "temperature",
        "min_temp",
        "max_temp",
        "target_temp_step",
        "hvac_action",
        "unit_of_measurement",
        "device_class",
        "current_position",
        "media_title",
    )
    return {k: state.attributes[k] for k in keys if k in state.attributes}


def _item(state: State) -> dict[str, Any]:
    return {
        "entity_id": state.entity_id,
        "name": state.attributes.get("friendly_name") or state.entity_id,
        "domain": state.entity_id.split(".", 1)[0],
        "state": state.state,
        "state_text": _state_text(state),
        "on": state.state in ON_STATES,
        "controls": _controls(state),
        "attributes": _attributes(state),
    }


def build_panel(hass: HomeAssistant, config: dict[str, Any]) -> dict[str, Any]:
    """Return the panel payload for one glasses device."""
    entity_ids: list[str] = list(config.get("entities") or [])
    buckets: dict[str, list[dict[str, Any]]] = {}

    for entity_id in entity_ids:
        state = hass.states.get(entity_id)
        if state is None:
            continue
        domain = entity_id.split(".", 1)[0]
        bucket = GROUP_MAP.get(domain, "other")
        buckets.setdefault(bucket, []).append(_item(state))

    groups = []
    for key, label in GROUP_ORDER:
        items = buckets.get(key)
        if not items:
            continue
        items.sort(key=lambda item: item["name"])
        groups.append({"id": key, "name": label, "items": items})

    return {
        "version": PANEL_VERSION,
        "title": config.get("title") or "我的家",
        "style": config.get("style") or "list",
        "groups": groups,
        "total": sum(len(g["items"]) for g in groups),
    }
