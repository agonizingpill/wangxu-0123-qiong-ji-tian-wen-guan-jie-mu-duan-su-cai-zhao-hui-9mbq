# 业务操作路径

天文馆球幕节目段 → 可投映且版权窗口有效的素材包

| 接续来源 | 操作 | 可核验结果 |
|---|---|---|
| 上游登记 | `program` | `{"rank": 1, "score": 81}` |
| programs | `right` | `{"rank": 1, "score": 100}` |
| 上游登记 | `channel` | `{"rank": 1, "score": 81}` |
| rights、channels | `package` | `{"rank": 1, "score": 97}` |
| packages | `screening` | `{"rank": 1, "score": 90}` |
| 目录检索 | `recall-dome-programs` | 按检索词返回排名与来源 |
| 目录检索 | `open-review-group` | 四席的桌号、篇目与放映场次 |
| 组号 | `submit-review-opinions` / `inspect-review-opinions` | 每席实看篇目与意见 |

先执行 `python3 -m app demo`。示例会在临时数据库内重放当前结果、传入脏输入、撤回源记录、重新读取下游结果，并安装 96 个素材包为盲评会开组、收席意见。`fixtures/desk.json` 与 `fixtures/review.json` 可作为真实输入格式示例。
