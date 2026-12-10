# 请求字段和参照关系

- `program` 读取 title, duration，关联 无外部记录。示例请求 `{"ref": "sky-journey", "title": "北辰航迹", "duration": 42}`。
- `right` 读取 program_key, holder, expires, valid，关联 programs。示例请求 `{"ref": "right-sky", "program_key": "sky-journey", "holder": "星野社", "expires": "2027-02-01", "valid": true, "programs": "sky-journey"}`。
- `channel` 读取 dome, width，关联 无外部记录。示例请求 `{"ref": "dome-a", "dome": "A1", "width": 4096}`。
- `package` 读取 program_key, right_key, channel_key，关联 rights, channels。示例请求 `{"ref": "pack-1", "program_key": "sky-journey", "right_key": "right-sky", "channel_key": "dome-a", "rights": "right-sky", "channels": "dome-a"}`。
- `screening` 读取 package_key, start, seats，关联 packages。示例请求 `{"ref": "screen-1", "package_key": "pack-1", "start": "19:30", "seats": 120, "packages": "pack-1"}`。
- `open-review-group` 读取 words, showing, layout，关联 screenings（经目录检索）。示例请求 `{"ref": "group-1", "words": "月海", "showing": "2026-12-18", "layout": "same"}`。
- `submit-review-opinions` 读取 ref, seat, opinion（或 opinions 列表），关联 review groups。示例请求 `{"ref": "group-1", "opinions": [{"seat": "A1", "opinion": "剪接偏紧"}]}`。
- `inspect-review-opinions` 读取 ref（或 refs），返回每席实看篇目与意见。
