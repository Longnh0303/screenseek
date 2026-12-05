# TASK SPEC — Phase 5: Bổ sung theo đề cuối kỳ

> Bối cảnh: đề bài tập lớn cuối kỳ mới yêu cầu báo cáo dạng short research paper, khai báo
> công cụ AI, bảng đóng góp thành viên; yêu cầu BA cũ còn thiếu mục "ảnh hưởng của giải pháp".
> Planner tự tái cấu trúc báo cáo `report/` — Codex KHÔNG sửa `report/`, `slides/`, `src/`.
> Tuân thủ AGENTS.md (đặc biệt "Quy ước ngôn ngữ"). KHÔNG commit (tech lead sẽ commit).

## Bước 1 — BA mục 1: "Ảnh hưởng của giải pháp" (ba/main.tex)
- Thêm 1 tiểu mục, tối đa 1 trang, đặt cuối phần "Xác định bài toán và yêu cầu giải pháp"
  (sau "Phạm vi và ràng buộc"): bảng 3×2 (Cá nhân / Tổ chức / Xã hội × Cục bộ / Toàn cục)
  + 1 đoạn văn ngắn.
- Nêu cả tác động tích cực (rút ngắn thời gian tìm tham chiếu UI, tái sử dụng tri thức thiết kế,
  giảm chi phí...) và rủi ro (đồng nhất hoá thiết kế, bản quyền giao diện của bên thứ ba,
  phụ thuộc API LLM bên ngoài, quyền riêng tư khi gửi ảnh cho API).
- KHÔNG đưa số liệu mới; nếu cần số thì chỉ dùng số đã có trong eval/results.
- Giữ đúng style bảng sẵn có trong ba/main.tex (tabularx, cột L{..}/X, booktabs). Máy không có
  TeX nên không biên dịch được: kiểm tra kỹ cú pháp (cân bằng ngoặc, `&`, `\\`, ký tự `%`/`_`
  được escape), thêm \label và nhắc tới bảng bằng \ref trong đoạn văn.

## Bước 2 — README.md
Thêm các mục (tiếng Việt), không xoá nội dung cũ:
- "Dữ liệu & giấy phép": link Hugging Face, revision fcd10c2, CC-BY-4.0, trích dẫn RICO và
  Screen2Words.
- "Mô hình và thư viện": OpenCLIP ViT-L-14 laion2b_s32b_b82k, ViT-B-32 laion2b_s34b_b79k
  (đối chiếu configs/config.yaml), gpt-4o-mini, PyTorch, FAISS, rank-bm25, scikit-learn,
  Gradio — kèm phiên bản lấy từ requirements.txt.
- "Tái lập kết quả chính": chuỗi lệnh từ tải dữ liệu tới eval/run_eval.py, kèm thời gian chạy
  ước tính (lấy từ các báo cáo docs/tasks/phase*_report.md; không chạy lại pipeline nặng).
  Ghi chú chạy Python với `-X utf8` trên console Windows.
- "Đóng góp thành viên" và "Khai báo sử dụng AI": để placeholder `<!-- planner sẽ cung cấp -->`.

## Bước 3 — Kiểm tra
- pytest pass.
- Không sửa report/, slides/, src/.

## Báo cáo (ghi vào docs/tasks/phase5_report.md, tiếng Việt)
1. Nội dung bảng tác động (copy nguyên văn)
2. Diff README (tóm tắt các mục mới)
3. pytest
4. Sai khác so với spec
