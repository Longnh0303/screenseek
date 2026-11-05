# Phase 4 — Video demo dự phòng

- Thời điểm: 2026-11-06T04:12:35+07:00.
- Video: `docs/demo.webm`; 95.9 giây; 7.43 MB; Chromium headless 1440×900, DPR=1; không có âm thanh.
- Định dạng: Không có ffmpeg trong PATH; giữ video WebM nguyên bản.
- Bản ffmpeg đi kèm Playwright chỉ có encoder VP8/PNG, không có H.264. Đã đọc metadata video: VP8, 1440×900, 25 fps, thời lượng thực 95,80 giây; kiểm tra trực quan bốn khung tại 16, 38, 65 và 92 giây (`logs/demo_montage.png`).
- Đã tìm `login screen with google button`, mở panel chi tiết và Components; upload `data/images/118.jpg` (SQLite xác nhận split test), tìm ảnh tương tự và mở chi tiết.
- Ba lượt Trợ lý đã đợi trả lời đầy đủ, có citation màn hình:
  1. Tìm vài màn hình đặt món ăn có nút thêm vào giỏ → `search_screens`.
  2. Màn hình thứ 2 có những thành phần gì? → `get_screen_detail`.
  3. So sánh màn hình 1 và 3 → `compare_screens`.
- Lỗi JavaScript: 0; HTTP ≥400: 0.
- Kiểm tra bổ sung bằng Chrome DevTools ở `http://127.0.0.1:7860/`, viewport 1440×900: tìm văn bản trả 12 kết quả, chọn hạng 1 mở đúng panel màn hình #3108; các request queue/join và queue/data trả HTTP 200. Tab kiểm tra có một `ERR_CONNECTION_RESET` khi server đã được dừng chủ động; tab tạm đã đóng.
- Kiểm thử: 11 test mới cho chọn đúng split, xuất MP4/fallback WebM, ngưỡng 50 MB/idempotency và quản lý tiến trình; toàn bộ suite đạt **104 passed** (`.venv/Scripts/python.exe -m pytest -q`, 13,98 giây).
- Bằng chứng UI, transcript và PID: `logs/demo_validation.json`; log server: `logs/demo_server.log` (gitignore).
- Server do script tạo đã dừng: có.
- Video vượt 50 MB: không; không cần đổi .gitignore.
- Chạy lại: `.venv/Scripts/python.exe scripts/11_record_demo.py`.
- Không sửa `report/` hoặc `slides/`; không commit.
