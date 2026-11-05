# Phase 1 — Follow-up 1: Áp dụng quy ước ngôn ngữ

Spec `docs/tasks/phase1.md` vừa được bổ sung mục **"Quy ước ngôn ngữ"** ở cuối file.
Mục này thay thế chỉ dẫn "English labels" ở Step 4. Hãy đọc lại mục đó và chỉnh toàn bộ kết quả Phase 1 cho đúng:

1. **AGENTS.md**: thêm (hoặc cập nhật) mục "Quy ước" chứa nguyên văn các quy ước ngôn ngữ; viết lại toàn bộ AGENTS.md bằng tiếng Việt.
2. **README.md, docs/data_inspection.md, docs/data_stats.md, docs/tasks/phase1_report.md**: viết bằng tiếng Việt
   (thuật ngữ chuyên môn như embedding, BM25, view hierarchy, SQLite, ... giữ nguyên tiếng Anh).
3. **Docstring và comment** trong `src/`, `scripts/`, `tests/`: chuyển sang tiếng Việt.
   KHÔNG đổi tên biến, hàm, file; message của `logging` giữ tiếng Anh.
4. **Biểu đồ** (`report/figures/*.png`): nhãn trục, tiêu đề, chú thích bằng tiếng Việt;
   đặt font "DejaVu Sans" (vd. `matplotlib.rcParams["font.family"] = "DejaVu Sans"`) để hiển thị đủ dấu.
   Sinh lại cả 3 figure (300 dpi) và kiểm tra không có ký tự lỗi/ô vuông.
5. Không thay đổi logic xử lý dữ liệu hoặc schema DB. Sau khi sửa: chạy lại `pytest` (phải pass)
   và phần sinh EDA/figure; không cần tải lại dataset.
6. Commit message (nếu commit) bằng tiếng Anh.
7. Cập nhật `docs/tasks/phase1_report.md` (tiếng Việt, đúng định dạng "Report back")
   và thêm một dòng vào "Phase log" trong AGENTS.md ghi nhận follow-up này.
