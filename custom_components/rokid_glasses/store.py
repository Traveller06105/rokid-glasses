"""Persistent state for paired glasses: pairing codes and device records."""

from __future__ import annotations

import hashlib
import secrets
import time
from typing import Any, Callable

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import PAIR_CODE_LENGTH, PAIR_CODE_TTL, STORAGE_KEY, STORAGE_VERSION

ONLINE_WINDOW = 120
MAX_DEVICES = 8


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class GlassesStore:
    """Holds pairing codes and paired device records in .storage."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self.devices: dict[str, dict[str, Any]] = {}
        self.codes: dict[str, dict[str, Any]] = {}
        self._listeners: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.devices = data.get("devices") or {}
        self.codes = data.get("codes") or {}
        self._purge_codes()

    async def async_save(self) -> None:
        await self._store.async_save({"devices": self.devices, "codes": self.codes})
        for callback in list(self._listeners):
            callback()

    def async_add_listener(self, callback: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(callback)

        def _remove() -> None:
            if callback in self._listeners:
                self._listeners.remove(callback)

        return _remove

    def _purge_codes(self) -> None:
        now = time.time()
        for code in [c for c, v in self.codes.items() if v.get("expires", 0) <= now]:
            self.codes.pop(code, None)

    def new_code(self) -> str:
        self._purge_codes()
        while True:
            code = "".join(secrets.choice("0123456789") for _ in range(PAIR_CODE_LENGTH))
            if code not in self.codes:
                break
        now = time.time()
        self.codes[code] = {"created": now, "expires": now + PAIR_CODE_TTL}
        return code

    def verify_code(self, code: str) -> bool:
        self._purge_codes()
        record = self.codes.get(code)
        return bool(record and record.get("expires", 0) > time.time())

    def consume_code(self, code: str) -> bool:
        if not self.verify_code(code):
            return False
        self.codes.pop(code, None)
        return True

    def create_device(self, name: str, model: str, account_id: str | None) -> tuple[str, str]:
        device_id = secrets.token_hex(8)
        token = secrets.token_urlsafe(32)
        self.devices[device_id] = {
            "id": device_id,
            "name": name,
            "model": model,
            "account_id": account_id,
            "token_hash": _hash_token(token),
            "created": time.time(),
            "last_seen": time.time(),
            "battery": None,
            "online": True,
        }
        self._enforce_limit()
        return device_id, token

    def _enforce_limit(self) -> None:
        if len(self.devices) <= MAX_DEVICES:
            return
        oldest = sorted(self.devices.values(), key=lambda d: d.get("created", 0))
        for record in oldest[: len(self.devices) - MAX_DEVICES]:
            self.devices.pop(record["id"], None)

    def device_by_token(self, token: str) -> dict[str, Any] | None:
        if not token:
            return None
        digest = _hash_token(token)
        for record in self.devices.values():
            if secrets.compare_digest(record.get("token_hash", ""), digest):
                return record
        return None

    def device(self, device_id: str) -> dict[str, Any] | None:
        return self.devices.get(device_id)

    def touch(self, device_id: str, battery: float | None = None) -> None:
        record = self.devices.get(device_id)
        if not record:
            return
        record["last_seen"] = time.time()
        record["online"] = True
        if battery is not None:
            try:
                record["battery"] = round(float(battery), 1)
            except (TypeError, ValueError):
                pass

    def remove_device(self, device_id: str) -> bool:
        return self.devices.pop(device_id, None) is not None

    def is_online(self, record: dict[str, Any]) -> bool:
        return (time.time() - float(record.get("last_seen", 0))) < ONLINE_WINDOW
