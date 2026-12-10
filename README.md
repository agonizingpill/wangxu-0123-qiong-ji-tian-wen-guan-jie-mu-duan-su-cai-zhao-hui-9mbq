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
| 盲评派片 | `open-review-group` | words, showing, layout | seats, desks |
| 席意见 | `submit-review-opinions` | ref, opinions | seats |
| 组意见查询 | `inspect-review-opinions` | ref 或 refs | seats |

首次启动需要 Python 3.11.2，无需安装依赖。数据库默认写到 `data/service.sqlite3`。

```sh
python3 -m app seed
python3 -m app demo
python3 -m app commands --role operator
python3 -m app call submit-review-opinions --role viewer --body '{"ref": "group-1", "seat": "A1", "opinion": "东篇第二盘剪接偏紧"}'
python3 -m unittest
pytest -q
docker compose up -d --build --wait
```

`python3 -m app demo` 会安装 `fixtures/review.json` 中的 96 个素材包，并开出同样的组与不同布局的组，再把两条席意见归到实看的篇目。

HTTP 的 `POST /session` 接收 `role` 与 `password`，业务指令由 `POST /commands/<命令>` 执行。观测、操作、管理角色的本地开发密码依次为 `viewer-demo`、`operator-demo`、`admin-demo`。

每个业务命令都有 `inspect-`、`history-`、`withdraw-` 和 `list-` 对应入口。首次登记使用 0 版；更新携带 `expected_revision`。查询会逐层核对发布或撤回记录。只有管理角色可撤回记录，历史读取限于操作和管理角色。

运行说明见 [HTTP 命令](docs/http.md)、[持久化](docs/persistence.md)、[业务操作](docs/workflow.md)。采用 MIT 许可证。


## 在线接口

对当前有效的球幕节目段按标题和星区词分别召回，倒数秩融合；版权到期、像素和场次容量参与硬过滤。

```sh
python3 -m app call recall-dome-programs --body '{"words": "北辰", "constellation": "北辰", "showing": "2026-12-18", "pixels": 2048, "seats": 100}'
```

确认数据的在线传播时，查询 `inspect-screening` 可读取持久化回执。

## 盲评派片与席意见

馆员用检索词开组。排名最高的节目为东篇；其后第一个不同节目、且标题仍含检索词的结果为西篇。两篇都必须有放映权，否则不开组。

- `layout: "same"`：A 桌两席都看东篇，B 桌两席都看西篇，同桌两人可核对同一处剪接。
- `layout: "split"`：每桌各一席看东篇、一席看西篇，每桌都能讨论两篇的差别。

两种布局都保证东篇、西篇各占两席。开组后任一篇的素材包、版权、通道或节目失效，该组即关闭。派片只做一次检索和一次目录扫描，连续开组可在毫秒级完成。

评委凭席号交意见。意见以（组号, 席号）为唯一键，重复提交、两桌并发提交与同一幂等键的断线重试都只覆盖该席，不会重复计票。`inspect-review-opinions` 按组号返回每席实看的篇目与意见；没交的席 `opinion` 为 `null`。

```sh
python3 -m app call open-review-group --body '{"ref": "group-1", "words": "月海", "showing": "2026-12-18", "layout": "same"}'
python3 -m app call submit-review-opinions --role viewer --body '{"ref": "group-1", "opinions": [{"seat": "A1", "opinion": "剪接偏紧"}, {"seat": "B2", "opinion": "收束完整"}]}'
python3 -m app call inspect-review-opinions --body '{"ref": "group-1"}'
```

一次开一组用 `open-review-group`；连续开多组可用 `open-review-groups`（`count` 或 `refs`），它只检索、扫描一次目录，100 组约在几十毫秒内完成。
