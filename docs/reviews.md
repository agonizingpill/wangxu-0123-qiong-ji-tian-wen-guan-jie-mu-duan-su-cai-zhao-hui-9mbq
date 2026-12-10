# 盲评派片与席意见

馆员从球幕节目检索为盲评会派片。检索时用与 `recall-dome-programs` 相同的词、日期、像素与席位过滤；版权到期、像素不足、场次过小的素材包先被排除。

## 开组规则

- 检索结果中排名最高的节目作为「东篇」。
- 其后第一个**不同节目**、且标题仍含检索词的结果作为「西篇」。同一节目即使登记了多个素材包也只算一篇；失去放映权的西篇不能由不相关节目顶替。
- 拿不到两篇互不相同、各自都有放映权的节目时不开组，返回 `unlicensed`。
- 开组后，任一篇的素材包、版权、通道或节目失效，`inspect-review-group` 与 `inspect-review-opinions` 都返回 `status: "unavailable"`。

## 席位

每组两桌，每桌两席，共四席。东篇和西篇各占两席：

| 布局 | A 桌 | B 桌 |
|---|---|---|
| `same` | A1、A2 看东篇 | B1、B2 看西篇 |
| `split` | A1 看东篇，A2 看西篇 | B1 看东篇，B2 看西篇 |

`same` 让同桌两人核对同一处剪接；`split` 让每桌讨论两篇的差别。`layout` 省略时默认为 `same`。

`open-review-group` 的请求字段：`ref`、`words`、`showing`（ISO 日期）、`layout`，可选 `expected_revision` 与 `source`。返回每席的 `desk`、`side`（`east`/`west`）、`title`、`package_key`、`screening`，以及每桌的 `mode`。

## 席意见

`submit-review-opinions` 接受单个席 `{"ref", "seat", "opinion"}` 或一批 `{"ref", "opinions": [{"seat", "opinion", ...}]}`。意见以（组号, 席号）为唯一键：

- 重复提交同一席只更新该席，不重复计票。
- 两桌并发提交由数据库事务串行化，结果一致。
- 断线后以同一 `Idempotency-Key`、同一请求体重试返回上次回执；同一键配不同请求体返回 409。
- 提交时把该席当下实看的节目一并记录，之后即使重新派片也不会把旧意见改挂到别的篇目。

`inspect-review-opinions` 按组号（或 `refs` 批量）返回每席的 `desk`、`episode`、`title`、`package_key`、`screening`、`opinion`。没交意见的席 `opinion` 为 `null`，其余字段仍按实看篇目填写；已关闭的组不再返回实看篇目。

## 性能

每组派片只做一次融合检索和一次目录扫描，四席结果直接依据这次扫描得出。按 96 个素材包、连续开 100 组的测试，单组请求的 p95 低于 12 毫秒。批量入口 `open-review-groups` 共享一次检索与扫描，因此整批更快；它把 `refs`（或 `prefix` 加 `count`）逐组写入，已存在的组号会让整批回滚。

持久化使用 SQLite WAL 与 `synchronous=NORMAL`；进程崩溃不会丢失已提交的事务，只有操作系统或掉电可能丢掉最后一笔。连接按数据库缓存复用，避免每次请求付出打开与关闭的检查点开销。
