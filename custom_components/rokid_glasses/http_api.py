"""HTTP endpoints used by the glasses agent."""

from __future__ import annotations

import time
from typing import Any

from aiohttp import web
from homeassistant.components import persistent_notification
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .const import CONF_ENTITIES, CONF_STYLE, CONF_TITLE, DOMAIN, URL_ACTION, URL_PAIR, URL_PANEL, URL_PING
from .panel import build_panel
from .store import GlassesStore

PAIR_ATTEMPT_LIMIT = 12
PAIR_ATTEMPT_WINDOW = 60
_pair_attempts: dict[str, list[float]] = {}


def _bearer(request: web.Request) -> str:
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return request.headers.get("X-Rokid-Token", "").strip()


def _rate_limited(remote: str) -> bool:
    now = time.time()
    attempts = [t for t in _pair_attempts.get(remote, []) if now - t < PAIR_ATTEMPT_WINDOW]
    attempts.append(now)
    _pair_attempts[remote] = attempts
    return len(attempts) > PAIR_ATTEMPT_LIMIT


def merged_config(hass: HomeAssistant) -> dict[str, Any]:
    """Merge the options of every configured entry."""
    entities: list[str] = []
    title = ""
    style = ""
    for entry in hass.config_entries.async_entries(DOMAIN):
        options = {**entry.data, **entry.options}
        for entity_id in options.get(CONF_ENTITIES) or []:
            if entity_id not in entities:
                entities.append(entity_id)
        title = title or options.get(CONF_TITLE) or ""
        style = style or options.get(CONF_STYLE) or ""
    return {"entities": entities, "title": title, "style": style}


class PairView(HomeAssistantView):
    """Exchange a short pairing code for a device token."""

    url = URL_PAIR
    name = "api:rokid_glasses:pair"
    requires_auth = False

    def __init__(self, hass: HomeAssistant, store: GlassesStore) -> None:
        self.hass = hass
        self.store = store

    async def post(self, request: web.Request) -> web.Response:
        remote = request.remote or "unknown"
        if _rate_limited(remote):
            return self.json({"ok": False, "error": "too_many_attempts"}, status_code=429)

        try:
            body = await request.json()
        except ValueError:
            return self.json({"ok": False, "error": "invalid_json"}, status_code=400)

        code = str(body.get("code", "")).strip()
        if not self.store.consume_code(code):
            return self.json({"ok": False, "error": "invalid_code"}, status_code=403)

        name = str(body.get("name") or "乐奇眼镜").strip()[:48]
        model = str(body.get("model") or "").strip()[:48]
        account_id = body.get("account_id")
        account_id = str(account_id)[:64] if account_id else None

        device_id, token = self.store.create_device(name, model, account_id)
        await self.store.async_save()

        persistent_notification.async_create(
            self.hass,
            f"眼镜「{name}」已完成配对，现在可以唤出智能体了。",
            title="乐奇眼镜",
            notification_id=f"{DOMAIN}_paired_{device_id}",
        )

        return self.json(
            {
                "ok": True,
                "device_id": device_id,
                "token": token,
                "panel": build_panel(self.hass, merged_config(self.hass)),
            }
        )


class PanelView(HomeAssistantView):
    """Return what the glasses should show right now."""

    url = URL_PANEL
    name = "api:rokid_glasses:panel"
    requires_auth = False

    def __init__(self, hass: HomeAssistant, store: GlassesStore) -> None:
        self.hass = hass
        self.store = store

    async def get(self, request: web.Request) -> web.Response:
        record = self.store.device_by_token(_bearer(request))
        if record is None:
            return self.json({"ok": False, "error": "unauthorized"}, status_code=401)

        self.store.touch(record["id"])
        return self.json(
            {
                "ok": True,
                "device": {
                    "id": record["id"],
                    "name": record.get("name"),
                    "battery": record.get("battery"),
                },
                "panel": build_panel(self.hass, merged_config(self.hass)),
            }
        )


class ActionView(HomeAssistantView):
    """Execute one action, restricted to the configured entities."""

    url = URL_ACTION
    name = "api:rokid_glasses:action"
    requires_auth = False

    def __init__(self, hass: HomeAssistant, store: GlassesStore) -> None:
        self.hass = hass
        self.store = store

    async def post(self, request: web.Request) -> web.Response:
        record = self.store.device_by_token(_bearer(request))
        if record is None:
            return self.json({"ok": False, "error": "unauthorized"}, status_code=401)

        try:
            body = await request.json()
        except ValueError:
            return self.json({"ok": False, "error": "invalid_json"}, status_code=400)

        entity_id = str(body.get("entity_id", ""))
        action = str(body.get("action", "toggle"))
        extra = body.get("data") or {}

        if entity_id not in merged_config(self.hass)["entities"]:
            return self.json({"ok": False, "error": "entity_not_allowed"}, status_code=403)

        state = self.hass.states.get(entity_id)
        if state is None:
            return self.json({"ok": False, "error": "entity_not_found"}, status_code=404)

        domain = entity_id.split(".", 1)[0]
        service, payload = _resolve(domain, action, extra)
        if service is None:
            return self.json({"ok": False, "error": "unsupported_action"}, status_code=400)

        payload["entity_id"] = entity_id
        try:
            await self.hass.services.async_call(domain, service, payload, blocking=True)
        except Exception as err:  # noqa: BLE001 - surfaced to the glasses
            return self.json({"ok": False, "error": str(err)}, status_code=500)

        self.store.touch(record["id"])
        await self.store.async_save()

        new_state = self.hass.states.get(entity_id)
        return self.json(
            {
                "ok": True,
                "panel": build_panel(self.hass, merged_config(self.hass)),
                "item": None if new_state is None else {
                    "entity_id": entity_id,
                    "state": new_state.state,
                    "name": new_state.attributes.get("friendly_name"),
                },
            }
        )


class PingView(HomeAssistantView):
    """Heartbeat from the glasses, carries battery level."""

    url = URL_PING
    name = "api:rokid_glasses:ping"
    requires_auth = False

    def __init__(self, hass: HomeAssistant, store: GlassesStore) -> None:
        self.hass = hass
        self.store = store

    async def post(self, request: web.Request) -> web.Response:
        record = self.store.device_by_token(_bearer(request))
        if record is None:
            return self.json({"ok": False, "error": "unauthorized"}, status_code=401)

        battery = None
        try:
            body = await request.json()
            battery = body.get("battery")
        except ValueError:
            pass

        self.store.touch(record["id"], battery)
        await self.store.async_save()
        return self.json({"ok": True})


def _resolve(domain: str, action: str, extra: dict[str, Any]) -> tuple[str | None, dict[str, Any]]:
    """Map a glasses action onto one Home Assistant service call."""
    if domain in ("scene", "script"):
        return ("turn_on" if action in ("run", "toggle", "on") else None), {}

    if domain == "cover":
        mapping = {"open": "open_cover", "close": "close_cover", "stop": "stop_cover", "toggle": "toggle"}
        return mapping.get(action), {}

    if action == "toggle":
        return "toggle", {}
    if action == "on":
        return "turn_on", _payload(domain, extra)
    if action == "off":
        return "turn_off", {}
    if action == "brightness" and domain == "light":
        pct = extra.get("brightness_pct")
        if pct is None:
            return None, {}
        return "turn_on", {"brightness_pct": max(1, min(100, int(pct)))}
    if action == "temperature" and domain == "climate":
        value = extra.get("temperature")
        if value is None:
            return None, {}
        return "set_temperature", {"temperature": float(value)}
    return None, {}


def _payload(domain: str, extra: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if domain == "light":
        if extra.get("brightness_pct") is not None:
            payload["brightness_pct"] = max(1, min(100, int(extra["brightness_pct"])))
        if extra.get("color_temp_kelvin") is not None:
            payload["color_temp_kelvin"] = int(extra["color_temp_kelvin"])
    if domain == "climate":
        if extra.get("temperature") is not None:
            payload["temperature"] = float(extra["temperature"])
        if extra.get("hvac_mode"):
            payload["hvac_mode"] = str(extra["hvac_mode"])
    return payload
