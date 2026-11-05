# Kiểm tra dataset

- Thời điểm kiểm tra: 2026-11-05T17:32:46.447095+00:00
- Dataset yêu cầu: `rootsautomation/RICO-Screen2Words`
- Dataset Hugging Face sau chuyển hướng: `bevaya/RICO-Screen2Words`
- Revision đã ghim: `fcd10c2cda2538ed71b1028984675fa29854283b`
- Kết quả: **PASS**

Số bản ghi dưới đây lấy từ metadata dataset, không phải kết quả quét toàn bộ dataset.

## train

- Số bản ghi theo metadata: 15743
- Số bản ghi đã stream: 3

| Tên trường chính xác | Feature trong dataset | Kiểu Python quan sát được |
| --- | --- | --- |
| `screenId` | `{"dtype": "int64", "_type": "Value"}` | `builtins.int` |
| `captions` | `{"feature": {"dtype": "string", "_type": "Value"}, "_type": "List"}` | `list[str]` |
| `file_name` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `app_package_name` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `play_store_name` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `category` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `average_rating` | `{"dtype": "float64", "_type": "Value"}` | `builtins.float` |
| `number_of_ratings` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `number_of_downloads` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `file_name_icon` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `file_name_semantic` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `semantic_annotations` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `view_hierarchy` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `image` | `{"_type": "Image"}` | `PIL.JpegImagePlugin.JpegImageFile` |
| `image_icon` | `{"_type": "Image"}` | `PIL.PngImagePlugin.PngImageFile` |
| `image_semantic` | `{"_type": "Image"}` | `PIL.PngImagePlugin.PngImageFile` |

### Các bản ghi thực đã lấy mẫu

- screenId `2`: 5 caption; view_hierarchy **có dữ liệu**; ảnh: `{"image": {"size": [1080, 1920], "mode": "RGB"}, "image_icon": {"size": [300, 300], "mode": "RGBA"}, "image_semantic": {"size": [1440, 2560], "mode": "RGBA"}}`.
  - Cấu trúc view hierarchy: `{"status": "present", "json_type": "dict", "top_level_keys": ["activity_name", "activity", "is_keyboard_deployed", "request_id"], "node_keys": {"scrollable-horizontal": 35, "draw": 35, "ancestors": 35, "clickable": 35, "pressed": 35, "focusable": 35, "long-clickable": 35, "enabled": 35, "bounds": 35, "visibility": 35, "content-desc": 35, "rel-bounds": 35, "focused": 35, "selected": 35, "scrollable-vertical": 35, "children": 18, "adapter-view": 35, "abs-pos": 35, "pointer": 35, "class": 35, "visible-to-user": 35, "resource-id": 30, "package": 30, "text": 7, "font-family": 7}}`.
- screenId `3`: 5 caption; view_hierarchy **có dữ liệu**; ảnh: `{"image": {"size": [1080, 1920], "mode": "RGB"}, "image_icon": {"size": [300, 300], "mode": "RGBA"}, "image_semantic": {"size": [1440, 2560], "mode": "RGBA"}}`.
  - Cấu trúc view hierarchy: `{"status": "present", "json_type": "dict", "top_level_keys": ["activity_name", "activity", "is_keyboard_deployed", "request_id"], "node_keys": {"scrollable-horizontal": 75, "draw": 75, "ancestors": 75, "clickable": 75, "pressed": 75, "focusable": 75, "long-clickable": 75, "enabled": 75, "bounds": 75, "visibility": 75, "content-desc": 75, "rel-bounds": 75, "focused": 75, "selected": 75, "scrollable-vertical": 75, "children": 26, "adapter-view": 75, "abs-pos": 75, "pointer": 75, "class": 75, "visible-to-user": 75, "resource-id": 40, "package": 40, "text": 25, "font-family": 2}}`.
- screenId `4`: 5 caption; view_hierarchy **có dữ liệu**; ảnh: `{"image": {"size": [1080, 1920], "mode": "RGB"}, "image_icon": {"size": [300, 300], "mode": "RGBA"}, "image_semantic": {"size": [1440, 2560], "mode": "RGBA"}}`.
  - Cấu trúc view hierarchy: `{"status": "present", "json_type": "dict", "top_level_keys": ["activity_name", "activity", "is_keyboard_deployed", "request_id"], "node_keys": {"scrollable-horizontal": 70, "draw": 70, "ancestors": 70, "clickable": 70, "pressed": 70, "focusable": 70, "long-clickable": 70, "enabled": 70, "bounds": 70, "visibility": 70, "content-desc": 70, "rel-bounds": 70, "focused": 70, "selected": 70, "scrollable-vertical": 70, "children": 36, "adapter-view": 70, "abs-pos": 70, "pointer": 70, "class": 70, "visible-to-user": 70, "resource-id": 26, "package": 26, "text": 19, "font-family": 2}}`.

## val

- Số bản ghi theo metadata: 2364
- Số bản ghi đã stream: 3

| Tên trường chính xác | Feature trong dataset | Kiểu Python quan sát được |
| --- | --- | --- |
| `screenId` | `{"dtype": "int64", "_type": "Value"}` | `builtins.int` |
| `captions` | `{"feature": {"dtype": "string", "_type": "Value"}, "_type": "List"}` | `list[str]` |
| `file_name` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `app_package_name` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `play_store_name` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `category` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `average_rating` | `{"dtype": "float64", "_type": "Value"}` | `builtins.float` |
| `number_of_ratings` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `number_of_downloads` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `file_name_icon` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `file_name_semantic` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `semantic_annotations` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `view_hierarchy` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `image` | `{"_type": "Image"}` | `PIL.JpegImagePlugin.JpegImageFile` |
| `image_icon` | `{"_type": "Image"}` | `PIL.PngImagePlugin.PngImageFile` |
| `image_semantic` | `{"_type": "Image"}` | `PIL.PngImagePlugin.PngImageFile` |

### Các bản ghi thực đã lấy mẫu

- screenId `21`: 5 caption; view_hierarchy **có dữ liệu**; ảnh: `{"image": {"size": [540, 960], "mode": "RGB"}, "image_icon": {"size": [300, 300], "mode": "RGBA"}, "image_semantic": {"size": [1440, 2560], "mode": "RGBA"}}`.
  - Cấu trúc view hierarchy: `{"status": "present", "json_type": "dict", "top_level_keys": ["activity_name", "activity", "is_keyboard_deployed", "request_id"], "node_keys": {"scrollable-horizontal": 28, "draw": 28, "ancestors": 28, "clickable": 28, "pressed": 28, "focusable": 28, "long-clickable": 28, "enabled": 28, "bounds": 28, "visibility": 28, "content-desc": 28, "rel-bounds": 28, "focused": 28, "selected": 28, "scrollable-vertical": 28, "children": 13, "adapter-view": 28, "abs-pos": 28, "pointer": 28, "class": 28, "visible-to-user": 28, "resource-id": 18, "package": 18, "text": 9, "font-family": 9}}`.
- screenId `23`: 5 caption; view_hierarchy **có dữ liệu**; ảnh: `{"image": {"size": [540, 960], "mode": "RGB"}, "image_icon": {"size": [300, 300], "mode": "RGBA"}, "image_semantic": {"size": [1440, 2560], "mode": "RGBA"}}`.
  - Cấu trúc view hierarchy: `{"status": "present", "json_type": "dict", "top_level_keys": ["activity_name", "activity", "is_keyboard_deployed", "request_id"], "node_keys": {"scrollable-horizontal": 21, "draw": 21, "ancestors": 21, "clickable": 21, "pressed": 21, "focusable": 21, "long-clickable": 21, "enabled": 21, "bounds": 21, "visibility": 21, "content-desc": 21, "rel-bounds": 21, "focused": 21, "selected": 21, "scrollable-vertical": 21, "children": 11, "adapter-view": 21, "abs-pos": 21, "pointer": 21, "class": 21, "visible-to-user": 21, "resource-id": 18, "package": 18, "text": 5}}`.
- screenId `32`: 5 caption; view_hierarchy **có dữ liệu**; ảnh: `{"image": {"size": [1080, 1920], "mode": "RGB"}, "image_icon": {"size": [300, 300], "mode": "RGBA"}, "image_semantic": {"size": [1440, 2560], "mode": "RGBA"}}`.
  - Cấu trúc view hierarchy: `{"status": "present", "json_type": "dict", "top_level_keys": ["activity_name", "activity", "is_keyboard_deployed", "request_id"], "node_keys": {"scrollable-horizontal": 163, "draw": 163, "ancestors": 163, "clickable": 163, "pressed": 163, "focusable": 163, "long-clickable": 163, "enabled": 163, "bounds": 163, "visibility": 163, "content-desc": 163, "rel-bounds": 163, "focused": 163, "selected": 163, "scrollable-vertical": 163, "children": 82, "adapter-view": 163, "abs-pos": 163, "pointer": 163, "class": 163, "visible-to-user": 163, "resource-id": 96, "package": 96, "text": 33, "font-family": 21}}`.

## test

- Số bản ghi theo metadata: 4310
- Số bản ghi đã stream: 3

| Tên trường chính xác | Feature trong dataset | Kiểu Python quan sát được |
| --- | --- | --- |
| `screenId` | `{"dtype": "int64", "_type": "Value"}` | `builtins.int` |
| `captions` | `{"feature": {"dtype": "string", "_type": "Value"}, "_type": "List"}` | `list[str]` |
| `file_name` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `app_package_name` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `play_store_name` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `category` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `average_rating` | `{"dtype": "float64", "_type": "Value"}` | `builtins.float` |
| `number_of_ratings` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `number_of_downloads` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `file_name_icon` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `file_name_semantic` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `semantic_annotations` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `view_hierarchy` | `{"dtype": "string", "_type": "Value"}` | `builtins.str` |
| `image` | `{"_type": "Image"}` | `PIL.JpegImagePlugin.JpegImageFile` |
| `image_icon` | `{"_type": "Image"}` | `PIL.PngImagePlugin.PngImageFile` |
| `image_semantic` | `{"_type": "Image"}` | `PIL.PngImagePlugin.PngImageFile` |

### Các bản ghi thực đã lấy mẫu

- screenId `118`: 5 caption; view_hierarchy **có dữ liệu**; ảnh: `{"image": {"size": [1080, 1920], "mode": "RGB"}, "image_icon": {"size": [300, 300], "mode": "RGBA"}, "image_semantic": {"size": [1440, 2560], "mode": "RGBA"}}`.
  - Cấu trúc view hierarchy: `{"status": "present", "json_type": "dict", "top_level_keys": ["activity_name", "activity", "is_keyboard_deployed", "request_id"], "node_keys": {"scrollable-horizontal": 133, "draw": 133, "ancestors": 133, "clickable": 133, "pressed": 133, "focusable": 133, "long-clickable": 133, "enabled": 133, "bounds": 133, "visibility": 133, "content-desc": 133, "rel-bounds": 133, "focused": 133, "selected": 133, "scrollable-vertical": 133, "children": 62, "adapter-view": 133, "abs-pos": 133, "pointer": 133, "class": 133, "visible-to-user": 133, "resource-id": 63, "package": 63, "text": 34, "font-family": 34}}`.
- screenId `126`: 5 caption; view_hierarchy **có dữ liệu**; ảnh: `{"image": {"size": [1080, 1920], "mode": "RGB"}, "image_icon": {"size": [300, 300], "mode": "RGBA"}, "image_semantic": {"size": [1440, 2560], "mode": "RGBA"}}`.
  - Cấu trúc view hierarchy: `{"status": "present", "json_type": "dict", "top_level_keys": ["activity_name", "activity", "is_keyboard_deployed", "request_id"], "node_keys": {"scrollable-horizontal": 25, "draw": 25, "ancestors": 25, "clickable": 25, "pressed": 25, "focusable": 25, "long-clickable": 25, "enabled": 25, "bounds": 25, "visibility": 25, "content-desc": 25, "rel-bounds": 25, "focused": 25, "selected": 25, "scrollable-vertical": 25, "children": 12, "adapter-view": 25, "abs-pos": 25, "pointer": 25, "class": 25, "visible-to-user": 25, "resource-id": 18, "package": 18, "text": 9, "font-family": 9}}`.
- screenId `133`: 5 caption; view_hierarchy **có dữ liệu**; ảnh: `{"image": {"size": [1080, 1920], "mode": "RGB"}, "image_icon": {"size": [300, 300], "mode": "RGBA"}, "image_semantic": {"size": [1440, 2560], "mode": "RGBA"}}`.
  - Cấu trúc view hierarchy: `{"status": "present", "json_type": "dict", "top_level_keys": ["activity_name", "activity", "is_keyboard_deployed", "request_id"], "node_keys": {"scrollable-horizontal": 38, "draw": 38, "ancestors": 38, "clickable": 38, "pressed": 38, "focusable": 38, "long-clickable": 38, "enabled": 38, "bounds": 38, "visibility": 38, "content-desc": 38, "rel-bounds": 38, "focused": 38, "selected": 38, "scrollable-vertical": 38, "children": 16, "adapter-view": 38, "abs-pos": 38, "pointer": 38, "class": 38, "visible-to-user": 38, "resource-id": 26, "package": 26, "text": 11, "font-family": 11}}`.

