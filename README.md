# 穹集 · 天文馆节目段素材召回

天文馆球幕节目段 → 可投映且版权窗口有效的素材包

## 工作台命令

| 操作 | HTTP / CLI 命令 | 主输入 | 结果字段 |
|---|---|---|---|
| 球幕节目 | `program` | title, duration | rank, score |
| 版权窗口 | `right` | program_key, holder, expires, valid | rank, score |
| 投影通道 | `channel` | dome, width | rank, score |
| 素材包 | `package` | program_key, right_key, channel_key | rank, score |
| 放映场次 | `screening` | package_key, start, seats | rank, score |

首次启动需要 Python 3.11.2，无需安装依赖。数据库默认写到 `data/service.sqlite3`。

```sh
python3 -m app seed
python3 -m app demo
python3 -m app commands --role operator
python3 -m app call inspect-screening --body '{"ref": "screen-1"}' 
python3 -m unittest
pytest -q
docker compose up -d --build --wait
```

HTTP 的 `POST /session` 接收 `role` 与 `password`，业务指令由 `POST /commands/<命令>` 执行。观测、操作、管理角色的本地开发密码依次为 `viewer-demo`、`operator-demo`、`admin-demo`。

每个业务命令都有 `inspect-`、`history-`、`withdraw-` 和 `list-` 对应入口。首次登记使用 0 版；更新携带 `expected_revision`。查询会逐层核对发布或撤回记录。只有管理角色可撤回记录，历史读取限于操作和管理角色。

运行说明见 [HTTP 命令](docs/http.md)、[持久化](docs/persistence.md)、[业务操作](docs/workflow.md)。采用 MIT 许可证。


## 在线接口

对当前有效的球幕节目段按标题和星区词分别召回，倒数秩融合；版权到期、像素和场次容量参与硬过滤。

```sh
python3 -m app call recall-dome-programs --body '{"words": "北辰", "constellation": "北辰", "showing": "2026-12-18", "pixels": 2048, "seats": 100}'
```

确认数据的在线传播时，查询 `inspect-screening` 可读取持久化回执。
