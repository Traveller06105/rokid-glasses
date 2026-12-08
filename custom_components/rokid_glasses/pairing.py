"""Pairing code generation and the user-facing prompt."""

from __future__ import annotations

import logging

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant

from .const import DOMAIN, PAIR_CODE_TTL

_LOGGER = logging.getLogger(__name__)

PROMPT = """在乐奇眼镜上打开「{agent}」智能体，输入下面的配对码：

# {code}

配对码 {minutes} 分钟内有效，且只能使用一次。过期后回到 Home Assistant 点一次「生成配对码」即可重新生成。"""


async def async_generate_code(hass: HomeAssistant, agent: str = "家里") -> str:
    """Mint a pairing code and surface it as a persistent notification."""
    store = hass.data[DOMAIN]["store"]
    code = store.new_code()
    await store.async_save()

    persistent_notification.async_create(
        hass,
        PROMPT.format(agent=agent, code=code, minutes=PAIR_CODE_TTL // 60),
        title="乐奇眼镜 · 配对码",
        notification_id=f"{DOMAIN}_pair_code",
    )
    _LOGGER.debug("Generated a new pairing code")
    return code
