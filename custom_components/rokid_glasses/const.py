"""Constants for the Rokid Glasses integration."""

DOMAIN = "rokid_glasses"

STORAGE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}.store"

CONF_ENTITIES = "entities"
CONF_TITLE = "title"
CONF_STYLE = "style"

DEFAULT_TITLE = "我的家"
DEFAULT_STYLE = "list"

STYLE_OPTIONS = [
    {"value": "list", "label": "清单：一屏多行，快速扫"},
    {"value": "tiles", "label": "大按钮：一次一个，镜腿切换"},
    {"value": "status", "label": "状态卡：只看不改"},
]

CONTROL_DOMAINS = [
    "light",
    "switch",
    "scene",
    "script",
    "climate",
    "cover",
    "fan",
    "input_boolean",
    "media_player",
    "humidifier",
    "vacuum",
]

PAIR_CODE_TTL = 15 * 60
PAIR_CODE_LENGTH = 6
PANEL_VERSION = 1

URL_PAIR = f"/api/{DOMAIN}/pair"
URL_PANEL = f"/api/{DOMAIN}/panel"
URL_ACTION = f"/api/{DOMAIN}/action"
URL_PING = f"/api/{DOMAIN}/ping"

STATE_TEXT = {
    "on": "开",
    "off": "关",
    "unavailable": "离线",
    "unknown": "未知",
    "open": "打开",
    "opening": "正在打开",
    "closed": "关闭",
    "closing": "正在关闭",
    "playing": "播放中",
    "paused": "已暂停",
    "idle": "待机",
    "standby": "待机",
    "heat": "制热",
    "cool": "制冷",
    "heat_cool": "自动",
    "auto": "自动",
    "dry": "除湿",
    "fan_only": "送风",
}
