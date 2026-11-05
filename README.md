# ScreenSeek

Tiểu dự án truy hồi ảnh chụp màn hình giao diện di động. Phase 1 thiết lập môi
trường và kiểm tra dataset trước khi chuẩn bị dữ liệu.

## Thiết lập môi trường (Windows PowerShell)

```powershell
uv venv --python 3.11
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
python -c "import torch; print(torch.cuda.is_available())"
```

`requirements.txt` ghim torch/torchvision CUDA 12.6 và dependency của Phase 1.
Sao chép `.env.example` thành `.env` nếu cần ở phase sau; bước kiểm tra không
cần OpenAI API key. Đường dẫn và tham số nằm trong `configs/config.yaml`, tương
đối theo thư mục gốc dự án. Các script nhận `--config` để chọn cấu hình khác.

Trên máy này, uv 0.11.32 báo lỗi liên kết phiên bản phụ của Python dù đã tải
interpreter và thử cài lại. Interpreter do uv tải vẫn hoạt động. Nếu gặp lỗi
`Missing expected target directory for Python minor version link`, chỉ định
trực tiếp interpreter đã có, không cần thay Python hệ thống:

```powershell
uv venv --python (Join-Path (uv python dir) 'cpython-3.11.15-windows-x86_64-none\python.exe')
```

## Kiểm tra dataset

```powershell
python scripts/01_inspect_dataset.py
```

Script stream một số bản ghi mỗi split, ghi `docs/data_inspection.md` và lưu
bằng chứng trong `data/raw/` được gitignore. Mã thoát 2 nghĩa là
`view_hierarchy` thiếu hoặc rỗng: STOP, không tiếp tục tạo parser, dataset,
database hoặc EDA. Xem `docs/tasks/phase1.md` và `docs/tasks/phase1_report.md`.

## Tạo dữ liệu và thống kê

Chỉ thực hiện sau khi bước kiểm tra đạt:

```powershell
python scripts/02_build_dataset.py
python -m pytest -q
```

Revision nguồn được ghim để tái lập. Hugging Face tự chuyển định danh dataset
yêu cầu sang `bevaya/RICO-Screen2Words`; tài liệu kiểm tra ghi rõ việc chuyển
hướng này, không thay bằng dataset khác.

- Cache Hub và Arrow nằm trong `data/raw/`.
- Ảnh chụp được lưu dưới dạng JPEG RGB trong `data/images/`, cạnh dài nhất
  1024 pixel, chất lượng 90, giữ tỷ lệ với sai số làm tròn pixel.
- Ảnh semantic giữ kích thước và kênh màu gốc, lưu dưới dạng PNG không mất dữ
  liệu trong `data/images_semantic/`.
- `data/db/screenseek.db` lưu caption, UI text hiển thị, số lượng component,
  đường dẫn ảnh tương đối và kích thước ảnh chụp đã lưu.
- `docs/data_stats.md` cùng ba PNG 300 dpi trong `report/figures/` tổng hợp mọi
  split. Thống kê dùng cả năm caption và có thêm kết quả của caption đầu tiên.
- Nhãn trục và tiêu đề biểu đồ dùng tiếng Việt với font DejaVu Sans.

Chạy lại sẽ bỏ qua ảnh đã có và upsert bản ghi database. Bộ tạo dữ liệu vẫn
phân tích từng bản ghi và kiểm tra tổng số bản ghi. View hierarchy thiếu/rỗng
cũng làm dừng quá trình này; JSON không rỗng nhưng sai định dạng sinh cảnh báo
và kết quả parser rỗng. Không dùng OCR hay nguồn thay thế. Thay cấu hình ảnh
không làm ảnh đã tồn tại được tạo lại.

## Sinh lại EDA mà không tải dataset

Khi SQLite đã có, chỉ gọi phần thống kê; không chạy lại script kiểm tra hoặc
script tạo dataset. Đoạn lệnh sau không gọi Hugging Face và không đổi dữ liệu:

```powershell
@"
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path("src").resolve()))
from screenseek.config import load_config
from screenseek.stats import write_statistics
config = load_config(Path("configs/config.yaml"))
summary = json.loads(config["paths"]["build_summary"].read_text(encoding="utf-8"))
write_statistics(config, summary)
"@ | python -X utf8 -
```

## Cấu trúc gói

- `config.py`: đọc YAML và cấu hình cache Hugging Face trong dự án.
- `vh_parser.py`: trích xuất node hiển thị bằng đệ quy, ánh xạ class/ancestors.
- `data.py`: chuẩn bị ảnh song song có giới hạn và tạo dataset idempotent.
- `db.py`: schema, index, upsert và các hàm `ScreenDatabase.get_screen`,
  `get_screens`, `iter_split`; dùng database qua context manager.
- `stats.py`: thống kê mô tả và biểu đồ matplotlib không tương tác.

Các module nằm trong `src/screenseek/`. Test gồm ba view hierarchy thực
(mỗi split một mẫu), STOP, JSON sai định dạng, khả năng hiển thị, ánh xạ
component, hàm SQLite, kiểm tra offline toàn trình thu nhỏ và idempotence.
Test ngôn ngữ đối chiếu nhãn biểu đồ và glyph tiếng Việt của DejaVu Sans.
Phase 1 không triển khai embedding, indexing/search, chatbot hoặc UI.

## Quy ước ngôn ngữ

Tài liệu, báo cáo, docstring, comment và nhãn biểu đồ dùng tiếng Việt. Giữ tên
biến, hàm, file, commit message và log bằng tiếng Anh; thuật ngữ chuyên môn như
embedding, BM25, view hierarchy, SQLite giữ nguyên. Xem `AGENTS.md` để biết
nguyên văn quy ước áp dụng cho Phase 1 và các phase sau.
