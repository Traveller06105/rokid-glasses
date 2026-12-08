# 乐奇眼镜 × Home Assistant 桥接（rokid_glasses）

Home Assistant 当控制面，眼镜上的 AIUI 智能体当纯终端。所有设备、布局、权限都在 HA 里改，眼镜不用重装。

## 目录

```
custom_components/rokid_glasses/
├── __init__.py        # 注册存储、HTTP 端点、配对服务
├── manifest.json      # 集成元信息
├── const.py           # 常量
├── store.py           # 配对码 + 已配对设备的持久化（.storage）
├── panel.py           # 生成「眼镜上该显示什么」的 JSON
├── http_api.py        # 四个端点：pair / panel / action / ping
├── pairing.py         # 生成 6 位码 + 通知
├── config_flow.py     # 添加集成与「配置」页
├── button.py          # 「生成配对码」按钮
├── sensor.py          # 「已配对眼镜」传感器
├── services.yaml      # rokid_glasses.generate_pairing_code
└── translations/      # 中英文文案
```

## 安装

### 方式一：HACS（推荐）

1. HACS → 右上角「⋮」→ 自定义存储库
2. 仓库地址填 `https://github.com/<你的用户名>/rokid-glasses`，类型选 **集成**
3. 在 HACS 里搜索「乐奇眼镜」→ 下载
4. 重启 Home Assistant

### 方式二：手动

把 `rokid_glasses` 整个文件夹放进 HA 的 `config/custom_components/`，重启 HA。

装好后在「设置 → 设备与服务 → 添加集成」里搜索「乐奇眼镜」。

## 配对流程

1. HA 里点实体「乐奇眼镜 生成配对码」（或调服务 `rokid_glasses.generate_pairing_code`）
2. 通知中心出现 6 位码，15 分钟内有效、一次性
3. 眼镜端 `POST /api/rokid_glasses/pair`，body `{"code":"123456","name":"我的眼镜"}`
4. 返回 `{"device_id","token","panel"}`，token 存进眼镜本地，之后所有请求带 `Authorization: Bearer <token>`

## 端点

| 方法 | 路径 | 认证 | 用途 |
|---|---|---|---|
| POST | `/api/rokid_glasses/pair` | 配对码 | 换设备 token |
| GET | `/api/rokid_glasses/panel` | Bearer | 拉当前面板 |
| POST | `/api/rokid_glasses/action` | Bearer | 执行动作 |
| POST | `/api/rokid_glasses/ping` | Bearer | 心跳 + 上报电量 |

动作请求体：

```json
{"entity_id": "light.living_room", "action": "toggle"}
{"entity_id": "light.living_room", "action": "brightness", "data": {"brightness_pct": 40}}
{"entity_id": "climate.bedroom", "action": "temperature", "data": {"temperature": 26}}
```

`action` 支持：`toggle` / `on` / `off` / `brightness` / `temperature` / `open` / `close` / `stop` / `run`。
**服务端只接受配置里勾选过的实体**，其他一律 403。

## 安全边界

- 配对码 6 位、15 分钟、一次性；同一 IP 每分钟最多 12 次尝试
- 设备 token 只存哈希（sha256），明文只在配对响应里出现一次
- 眼镜端不需要 Rokid 账号，也不需要 SN
- 局域网明文 HTTP 传输，别把这个端点暴露到公网；要用外网请套 HTTPS 反代
