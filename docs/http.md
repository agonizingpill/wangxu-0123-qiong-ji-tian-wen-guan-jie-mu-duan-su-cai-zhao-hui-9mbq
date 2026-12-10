# JSON transport

A client posts a JSON object with `role` and `password` to `/session`. Send the returned token as `Authorization: Bearer <token>`. `GET /commands` lists operations permitted for this role. `POST /commands/{operation}` accepts a JSON object. All successful responses contain JSON.

Supply an `Idempotency-Key` for a mutation that may be retried. The same operation, role and body return the stored result. Reusing the key with a different body returns 409. An operation that fails rolls back its mutation and its reply record.

`open-review-groups`, `submit-review-opinions` and the review reads rely on the same rules; see [盲评派片与席意见](reviews.md).

`GET /health` checks the database connection without requiring a session. Request bodies are limited to 256 KiB. Keep session responses out of logs.
