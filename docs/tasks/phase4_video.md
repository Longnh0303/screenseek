# Phase 4 — Việc giao Codex: video demo dự phòng

- Viết `scripts/11_record_demo.py`: khởi động app (như scripts/09_capture_ui.py), dùng Playwright
  `record_video` (headless Chromium, viewport 1440×900) quay 1–2 phút theo kịch bản:
  tìm văn bản "login screen with google button" → click mở panel chi tiết → tab "Tìm bằng ảnh"
  upload 1 ảnh test (vd data/images/30296.jpg) → tab "Trợ lý" 3 lượt tiếng Việt:
  "Tìm vài màn hình đặt món ăn có nút thêm vào giỏ" → "Màn hình thứ 2 có những thành phần gì?"
  → "So sánh màn hình 1 và 3" (chờ đủ câu trả lời mỗi lượt). Dừng vài giây giữa các bước để người xem theo kịp.
- Chuyển sang `docs/demo.mp4` (dùng ffmpeg nếu có, nếu không thì giữ .webm và ghi rõ). Nếu file > 50 MB
  thì thêm vào .gitignore.
- Tắt server khi xong; không commit. Ghi kết quả ngắn (tiếng Việt) vào docs/tasks/phase4_video_report.md.
