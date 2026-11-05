# ScreenSeek

ScreenSeek là tiểu dự án thạc sĩ về truy hồi ảnh chụp màn hình giao diện di động.
Phase 1 gồm thiết lập môi trường, kiểm tra dataset, sau đó chỉ chuẩn bị dữ liệu
và EDA khi có view hierarchy bắt buộc.

## Kiến trúc

- `configs/config.yaml` chứa đường dẫn và tham số; `src/screenseek/config.py`
  xác định đường dẫn tương đối theo thư mục gốc dự án bằng `pathlib`.
- `scripts/01_inspect_dataset.py` stream mẫu thực từ mỗi split và lưu bằng chứng
  trước khi cho phép tạo toàn bộ dataset.
- `vh_parser.py` xử lý cây RICO `activity.root`, content-desc dạng danh sách,
  node hiển thị, ánh xạ component theo ancestors và bộ đếm cảnh báo.
- `data.py` chuẩn bị batch ảnh song song có giới hạn; `db.py` quản lý SQLite và
  hàm tra cứu; `stats.py` sinh thống kê mô tả và biểu đồ tĩnh.
- Các phase sau có thể bổ sung BM25, CLIP/FAISS, Reciprocal Rank Fusion,
  Gradio và chatbot LLM. Không triển khai các chức năng này trong Phase 1.

## Cấu trúc thư mục

- `src/screenseek/`: gói Python có type hint.
- `scripts/`: các điểm vào dòng lệnh.
- `configs/`: cấu hình YAML dùng chung.
- `tests/`: test pytest và fixture view hierarchy thực sau khi kiểm tra đạt.
- `data/raw/`, `data/images/`, `data/images_semantic/`, `data/db/`: dữ liệu được gitignore.
- `docs/`, `docs/tasks/`: kết quả kiểm tra, đặc tả công việc và báo cáo.
- `eval/`, `report/figures/`, `slides/`: tài liệu đánh giá và sản phẩm học thuật.

## Quy ước

- Dùng Python 3.11 trong `.venv` do uv tạo, không dùng Python hệ thống.
- Ghim phiên bản dependency; cài torch/torchvision CUDA từ wheel index cu126.
- Đặt đường dẫn và tham số điều chỉnh trong cấu hình; dùng `pathlib`, type hint,
  docstring và logging thay vì print, trừ phần tóm tắt của script.
- Dùng seed 42 khi có yếu tố ngẫu nhiên; không commit dữ liệu hoặc bí mật.
- View hierarchy thiếu hoặc rỗng là điều kiện STOP bắt buộc sau bước kiểm tra.
  Không tự tạo view hierarchy, không thay bằng OCR, caption hay dataset khác.
- Không triển khai embedding, search, chatbot hoặc UI trong Phase 1.

### Quy ước ngôn ngữ (bổ sung — áp dụng cho Phase 1 và mọi phase sau)
> Phần này thay thế mọi chỉ dẫn ngôn ngữ trước đó trong spec (ví dụ "English labels" ở Step 4).

- Tài liệu (AGENTS.md, README.md, docs/*) và mọi báo cáo gửi lại: viết bằng tiếng Việt.
- Docstring và comment trong code: tiếng Việt.
- Nhãn trục, tiêu đề, chú thích biểu đồ: tiếng Việt; dùng font "DejaVu Sans" để hiển thị đủ dấu.
- Tên biến, hàm, file, commit message, log: tiếng Anh.
- Thuật ngữ chuyên môn (embedding, BM25, view hierarchy, ...) giữ nguyên tiếng Anh.
- Báo cáo cuối cùng gửi tôi (mục 1–7): viết bằng tiếng Việt.

## Nhật ký giai đoạn (Phase log)

- Phase 1 (2026-11-06, Asia/Bangkok): đã thiết lập môi trường, kiểm tra bằng
  streaming, phân tích node hiển thị, chuẩn bị ảnh, tạo SQLite, EDA và test hồi quy.
  Cả chín mẫu kiểm tra có view hierarchy không rỗng nên không kích hoạt STOP.
  Hai lần tạo toàn bộ dữ liệu đều đạt 22.417 bản ghi: train 15.743, val 2.364,
  test 4.310; không có cảnh báo JSON sai định dạng hoặc chức năng phase sau.
  Lần chạy lại bỏ qua cả 44.834 ảnh. Đã xác nhận Python 3.11.15 và torch CUDA
  12.6 trên RTX 3060. Xem `docs/tasks/phase1_report.md` để biết bằng chứng nghiệm thu.
- Phase 1 — follow-up 1 (2026-11-06, Asia/Bangkok): áp dụng nguyên văn quy ước
  ngôn ngữ; chuyển tài liệu, docstring và nhãn biểu đồ sang tiếng Việt; dùng
  DejaVu Sans; chạy lại pytest và sinh EDA/ba biểu đồ từ SQLite sẵn có, không
  tải lại dataset, không đổi logic dữ liệu hoặc schema DB.
