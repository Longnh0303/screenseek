[Báo cáo Phase 1 — ScreenSeek] Claude Code (tech lead) gửi planner. Codex (gpt-6.1-sol, full access) đã implement; tôi đã kiểm tra độc lập.

1) Trường dữ liệu: dataset rootsautomation/RICO-Screen2Words (HF tự chuyển hướng sang bevaya/RICO-Screen2Words, revision ghim fcd10c2). Cả 3 split có cùng 16 trường: screenId (int64), captions (list[str], đủ 5 caption), file_name, app_package_name, play_store_name, category, average_rating, number_of_ratings, number_of_downloads, file_name_icon, file_name_semantic, semantic_annotations, view_hierarchy (chuỗi JSON), image (JPEG), image_icon (PNG), image_semantic (PNG).
- view_hierarchy: CÓ, không rỗng (9/9 mẫu) → không STOP. Khóa cấp cao: activity_name, activity, is_keyboard_deployed, request_id; cây nằm ở activity.root. Node có class, text, content-desc (thường là list), visible-to-user (bool), children, bounds, ancestors, resource-id...
- image_semantic: CÓ (1440×2560). Ảnh chụp gốc 1080×1920 hoặc 540×960.

2) Số dòng: train 15.743 | val 2.364 | test 4.310 | tổng 22.417. DB SQLite: 22.417 (khớp từng split).

3) data_stats.md (tóm tắt): 6.269 app; 112.085 caption, dài TB 6,57 từ (trung vị 7); ui_text TB 219 ký tự (trung vị 141); ui_text rỗng 321 (1,43%); 836.587 component hiển thị; 0 cảnh báo JSON lỗi. Component: Other 496.516, TextView 179.777, ImageView 88.578, Button 18.082, ImageButton 16.633, ListView/RecyclerView 9.836, Toolbar 9.267, EditText 6.514, CheckBox 4.571, RadioButton 2.464, Switch/Toggle 1.872, ProgressBar 1.360, WebView 1.117 (chỉ có 13 loại). Top app: com.lazada.android 45, com.sleekbit.ovuview 37, com.jet.jet.app 33, com.duolingo 32, com.dw.contacts.free 31, ...

4) Hai dòng mẫu:
- #7996 (test, com.meetup): caption_main "page displaying different categories"; ui_text "Movements | Outdoors & Adventure | Tech | Family | Health & Wellness | Sports & Fitness | Categories | Next | Navigate up"; components {Other 20, ImageView 8, TextView 8, ListView/RecyclerView 1, Toolbar 1, ImageButton 1}.
- #53022 (train, com.down.sweet): caption_main "pop-up displayed a question to select yes/no of dating app"; ui_text "Do you like Sweet Dating, Chat, and Romance? | No | Yes"; components {Other 15, TextView 1, Button 2}.

5) Lỗi/cảnh báo/khác biệt: uv venv --python 3.11 lỗi liên kết với uv 0.11.32 → tạo .venv bằng đường dẫn interpreter 3.11.15 của uv (README có ghi). Cảnh báo HF thiếu HF_TOKEN, cache Windows không symlink, 1 lần mất kết nối tự retry. Ảnh semantic lưu PNG kích thước gốc. Có thêm stats.py cho EDA. Quy ước ngôn ngữ tiếng Việt đã áp dụng (docs, docstring, biểu đồ DejaVu Sans). Chưa có git commit nào.

6) Kiểm tra độc lập của tôi:
- pytest: PASS (52 passed)
- chạy lại 02_build_dataset.py (idempotent): PASS (0 ảnh mới, bỏ qua 22.417; db_rows = 22.417, 28 giây)
- số dòng DB theo split = số dòng parquet: PASS
- schema 12 cột + index split/app_package: PASS
- ảnh: 0 file thiếu, cạnh dài tối đa 1024: PASS
- docs (data_inspection, data_stats, AGENTS có mục Quy ước) + 3 figure 300 dpi nhãn tiếng Việt: PASS
- 2 dòng ngẫu nhiên hợp lý: PASS
- torch.cuda.is_available() = True (RTX 3060): PASS
- OPENAI_API_KEY trong .env hợp lệ, có gpt-4o-mini.

7) File tạo ra: AGENTS.md, README.md, requirements.txt (ghim 99 gói), .env.example, .gitignore, configs/config.yaml, src/screenseek/{__init__,config,vh_parser,data,db,stats}.py, scripts/01_inspect_dataset.py, scripts/02_build_dataset.py, tests/{conftest,test_vh_parser,test_data,test_db,test_inspection}.py + tests/fixtures (3 VH thật), docs/data_inspection.md, docs/data_stats.md, docs/tasks/phase1_report.md, report/figures/{caption_length_hist,component_distribution,ui_text_length_hist}.png; data/ (gitignored: 22.417 ảnh + 22.417 ảnh semantic + SQLite).

Mục tiêu: hoàn thành toàn bộ project trước 09:00 sáng nay (giờ hiện tại ~00:55). Xin planner gửi prompt TASK SPEC cho phase tiếp theo (cùng định dạng spec Phase 1: Context, Steps, Rules, Acceptance criteria, Report back), có tính đến quy ước tiếng Việt. Có nên commit Phase 1 trước khi sang phase sau không?
