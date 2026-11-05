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
- Phase 2: `embed.py` encode CLIP B-32 pad/crop, L-14 pad và semantic B-32;
  `index.py` lưu FlatIP theo gallery và benchmark HNSW; `lexical.py` chỉ lập
  chỉ mục `ui_text` + `play_store_name`, tuyệt đối không dùng caption.
- `search.py` cung cấp `SearchEngine`, RRF và weighted fusion; `evaluation.py`
  chọn model/alpha chỉ trên val rồi đánh giá toàn bộ caption test;
  `clustering.py` chọn K bằng silhouette và cập nhật `cluster_id`.
- Schema Phase 2 thêm `category`, `play_store_name`, `cluster_id` bằng migration
  idempotent. Upsert dataset giữ nguyên `cluster_id`. Cache embedding/index
  kiểm tra fingerprint và thứ tự ID trước khi sử dụng lại.
- Phase 3: `get_engine()` cache singleton và warm-up gallery all; mode `hybrid`
  là weighted α=0,6 với L-14 pad, `rrf` tách riêng. Khóa `hybrid` trong kết quả
  Phase 2 vẫn là RRF, không đổi số liệu đã lưu.
- `chatbot.py` dùng OpenAI function calling có schema chặt, tối đa bốn vòng tool,
  prompt `prompts/system_vi.md`; state lịch sử/ảnh/last_results riêng từng phiên.
  Tool chi tiết/so sánh chỉ nhận ID trong last_results, bỏ Layout/Other; không gửi
  đường dẫn ảnh cục bộ cho model. Log telemetry không có key hoặc base64 ảnh.
- `app.py` cung cấp bốn tab Gradio; `scripts/run_app.py` chỉ mở localhost mặc định.
  `eval/chatbot_eval.py` đánh giá 20 kịch bản thật; `phase3_evaluation.py` bổ sung
  same-app retrieval và paired screen-block bootstrap từ cache Phase 2.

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
- Phase 2 cho phép embedding, index, search, đánh giá và phân cụm; vẫn không
  triển khai chatbot hoặc UI. Caption chỉ dùng truy vấn đánh giá và mô tả cụm.
- Phase 3 cho phép app và trợ lý theo `docs/tasks/phase3.md`; caption có thể hiển
  thị trong panel/tool chi tiết, nhưng tuyệt đối không dùng caption lập BM25.
  Khi chạy app để kiểm thử/chụp ảnh, phải tắt server do mình tạo sau khi xong.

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
- Phase 2 (2026-11-06, Asia/Bangkok): migration category/play_store_name/
  cluster_id và ánh xạ Layout; build lại đủ 22.417 bản ghi, bỏ qua 44.834 ảnh.
  Đã encode B-32 pad/crop, L-14 pad và semantic B-32 pad; tạo FlatIP, BM25,
  SearchEngine RRF/weighted, benchmark HNSW và đánh giá đủ 21.550 caption test.
  Val chọn L-14 pad, alpha 0,6; test R@10: RRF 35,82%, weighted 38,47%.
  K-means chọn K=10, silhouette 0,012391 trên 5.000 mẫu; cập nhật mọi cluster_id.
  Xem `docs/tasks/phase2_report.md`, `docs/eval_results.md`, `docs/clusters.md`;
  không triển khai chatbot/UI và không commit.
- Phase 3 (2026-11-06, Asia/Bangkok): hoàn thành ứng dụng Gradio bốn tab, engine
  singleton L-14 pad / weighted α=0,6, trợ lý gpt-4o-mini với năm tool và state
  riêng từng phiên. Đánh giá 20 kịch bản/26 lượt thật; có kiểm thử client giả,
  xử lý thiếu ảnh/key/lỗi API, citation và giới hạn vòng tool. Đã đo latency
  50 truy vấn/mode trên gallery 22.417 màn hình; tạo bốn ảnh bằng Chromium headless
  1440×900, DPR=2. Bước 0 làm sau cùng: 3.864 truy vấn same-app, bootstrap ghép cặp
  1.000 lần theo 4.310 màn hình/năm caption, đổi tên cụm 1. Giữ nguyên kết quả
  Phase 2 và semantic âm tính. Xem `docs/tasks/phase3_report.md`; không commit.
