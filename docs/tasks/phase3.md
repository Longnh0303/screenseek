# TASK SPEC — ScreenSeek Phase 3: Ứng dụng tìm kiếm + trợ lý hội thoại LLM

> Ưu tiên (từ planner): Bước 1–3 (app + chatbot chạy được) > Bước 4–5 > Bước 0.
> Nếu thiếu thời gian, làm Bước 0 sau cùng. Ngân sách: ~1,5 giờ.

## Bối cảnh
Phase 2 xong: SearchEngine (BM25 / CLIP / RRF / weighted), embedding B-32 & L-14 (pad/crop),
FAISS Flat + HNSW, đánh giá, phân cụm (cluster_id trong DB, K=10). Kết quả chính:
L-14 pad tốt hơn BM25; weighted fusion α=0,6 tốt nhất (R@10 0,385). OPENAI_API_KEY có
trong .env, dùng gpt-4o-mini. Phase này xây ứng dụng web Gradio + trợ lý hội thoại có
function calling, đánh giá trợ lý, và bổ sung nhỏ cho đánh giá.

## Bước 0 — Bổ sung đánh giá (làm sau cùng nếu thiếu thời gian)
- Giao thức Image→Image "cùng ứng dụng": truy vấn = ảnh chụp test thuộc app có ≥2 màn hình
  trong test; gallery = toàn bộ ảnh chụp test TRỪ chính truy vấn; liên quan = cùng
  app_package. Metric: P@5, P@10, mAP@10, kèm baseline ngẫu nhiên (tính giải tích hoặc
  trung bình 100 lần xáo trộn). So sánh B-32 pad và L-14 pad. Ghi số truy vấn hợp lệ.
- Bootstrap theo màn hình (resample 4.310 màn hình test kèm 5 truy vấn của mỗi màn hình,
  1.000 lần, seed 42): CI 95% cho R@10 và MRR của BM25, L-14 pad, RRF, Weighted;
  CI 95% của hiệu (Weighted − L-14) và (Weighted − BM25).
- Giữ nguyên kết quả semantic→screenshot (kết quả âm tính), KHÔNG xoá.
- Đổi tên cụm 1 thành "Chào mừng / giới thiệu ứng dụng" (docs/clusters.md + nơi lưu tên cụm).
- Cập nhật docs/eval_results.md + eval/results/*.json.

## Bước 1 — Cấu hình SearchEngine cho ứng dụng
- Mặc định: CLIP = L-14 pad (cả truy vấn văn bản lẫn ảnh); mode "hybrid" = weighted
  α=0,6 (lấy từ config); thêm mode "rrf". Gallery mặc định = all (22.417).
- Load một lần (singleton), warm-up khi khởi động.
- Đo latency search_text và search_image trên gallery all: 50 truy vấn, p50/p95 (ms),
  tách theo mode → docs/latency.md (phục vụ NFR01).
- Mỗi kết quả bổ sung: cluster_id, cluster_name, rank_bm25, rank_clip, score_bm25, score_clip.

## Bước 2 — Trợ lý hội thoại (src/screenseek/chatbot.py)
- OpenAI Python SDK, model trong config (mặc định gpt-4o-mini), temperature 0,2,
  tối đa 4 vòng gọi tool mỗi lượt người dùng.
- Tools (JSON schema chặt, mô tả tool bằng tiếng Anh cho model):
  - search_screens(query: str [mô tả UI ngắn bằng tiếng Anh], k: int=5 (1–10),
      mode: "hybrid"|"rrf"|"bm25"|"clip" = "hybrid", category: str|null, app: str|null)
  - search_by_image(k: int=5) — dùng ảnh người dùng gửi trong phiên; không có ảnh → trả lỗi rõ ràng.
  - get_screen_detail(screen_id: int) — captions, app, play_store_name, category,
      cluster_name, ui_text (cắt 800 ký tự), components (bỏ Layout/Other), n_components.
  - compare_screens(screen_ids: list[int] 2–3) — dữ liệu song song: components, phần ui_text, category.
  - list_categories() — danh sách category hợp lệ + số màn hình.
- Kết quả tool trả về có số thứ tự 1..k. Phiên lưu `last_results` (danh sách screen_id
  theo thứ tự) và đưa vào ngữ cảnh để hiểu "màn hình thứ 2", "cái đầu tiên".
- System prompt (viết trong file prompts/system_vi.md, không hard-code):
  trả lời tiếng Việt; khi cần tìm thì dịch ý người dùng thành truy vấn tiếng Anh ngắn gọn
  kiểu mô tả màn hình; CHỈ trả lời dựa trên kết quả tool; không bịa thành phần; không tìm
  thấy thì nói rõ và gợi ý diễn đạt lại; trích dẫn màn hình dạng [#screen_id]; câu hỏi
  ngoài phạm vi UI thì trả lời ngắn, không gọi tool.
- Ảnh người dùng gửi: lưu vào phiên cho search_by_image VÀ gửi kèm cho model
  (image_url base64, detail="low") để model mô tả được ảnh nếu được hỏi.
- API: `Assistant.chat(session, text, image=None) -> {answer, screens: list[dict], tool_calls: list}`
  (screens = các màn hình xuất hiện trong tool của lượt này, theo thứ tự).
- Log mỗi lượt vào logs/chat_YYYYMMDD.jsonl: thời gian, tool + args, latency, tokens.
- Lỗi OpenAI/mạng/thiếu key → thông báo thân thiện; tab tìm kiếm vẫn hoạt động.

## Bước 3 — Ứng dụng Gradio (src/screenseek/app.py, scripts/run_app.py)
- Tab "Tìm bằng văn bản": ô truy vấn, chọn mode (Hybrid/RRF/BM25/CLIP), slider k (5–30,
  mặc định 12), dropdown category (từ DB), ô app; Gallery nhãn "#hạng · điểm · caption".
  Click 1 ảnh → panel chi tiết: ảnh lớn, 5 caption, app, category, cụm, ui_text,
  bảng components, rank_bm25/rank_clip/điểm (NFR05). Hiện thời gian tìm (ms).
- Tab "Tìm bằng ảnh": upload ảnh, k, category; Gallery + panel chi tiết; 3 ảnh ví dụ
  (lấy từ tập test) bằng gr.Examples.
- Tab "Trợ lý": gr.Chatbot (type="messages") + gr.MultimodalTextbox (văn bản + ảnh);
  Gallery các màn hình của lượt gần nhất; nút "Cuộc trò chuyện mới"; ví dụ:
  "Tìm cho tôi vài màn hình đăng nhập bằng Google", "Màn hình thứ 2 có những thành phần gì?",
  "So sánh màn hình 1 và 3", "Tìm màn hình giỏ hàng của ứng dụng mua sắm".
- Tab "Giới thiệu": mô tả ngắn hệ thống + bảng kết quả chính đọc từ eval/results.
- Chạy `python scripts/run_app.py` → http://127.0.0.1:7860 (cờ --share tuỳ chọn);
  allowed_paths cho data/images.

## Bước 4 — Đánh giá trợ lý (eval/chatbot_eval.py, eval/chatbot_cases.yaml)
- 20 kịch bản: tìm kiếm tiếng Việt (6), tiếng Anh (3), có lọc category (2), hỏi tiếp theo
  thứ tự trong hội thoại nhiều lượt (3), so sánh (2), tìm bằng ảnh có đính kèm ảnh test (2),
  ngoài phạm vi (2, kỳ vọng không gọi tool).
- Mỗi kịch bản ghi tool kỳ vọng. Đo: độ chính xác chọn tool (tập tool gọi == kỳ vọng),
  tính hợp lệ tham số (k trong khoảng, category hợp lệ, screen_id thuộc last_results),
  latency mỗi lượt p50/p95, token trung bình, chi phí ước tính.
- Kiểm tra bám sát tự động: với câu hỏi chi tiết/so sánh, mọi loại component được nêu
  trong câu trả lời phải có trong dữ liệu tool trả về.
- Xuất eval/results/chatbot_eval.json + docs/chatbot_eval.md (bảng tổng hợp + transcript
  đầy đủ 20 kịch bản để chấm định tính).

## Bước 5 — Ảnh chụp giao diện cho báo cáo/slide
- Playwright (headless Chromium, viewport 1440×900, deviceScaleFactor 2): chạy app,
  thao tác demo rồi chụp → report/figures/ui_text_search.png (truy vấn "login screen with
  google button" + panel chi tiết mở), ui_image_search.png, ui_chatbot.png (hội thoại 2–3 lượt
  tiếng Việt có gallery kết quả), ui_about.png.
- Nếu Playwright không cài được trên Windows thì báo lại, không chặn các bước khác.

## Quy tắc
- Tuân thủ AGENTS.md. Không thay đổi kết quả Phase 2 (chỉ bổ sung).
- Unit test với OpenAI client giả lập: dispatch tool, xử lý tham số sai, hiểu thứ tự
  ("thứ 2" → last_results[1]), thiếu ảnh cho search_by_image, lỗi API.
- Không commit .env, logs/.
- Cập nhật AGENTS.md (kiến trúc + Phase log) và README (cách chạy app, cách chạy chatbot_eval).

## Tiêu chí nghiệm thu
- pytest pass; `python scripts/run_app.py` chạy, cả 4 tab hoạt động.
- Kịch bản demo chạy đúng: (1) tìm văn bản; (2) tìm bằng ảnh; (3) trợ lý: tìm bằng tiếng
  Việt → hỏi "màn hình thứ 2 có gì" → "so sánh 1 và 3".
- docs/latency.md, docs/chatbot_eval.md, eval/results/chatbot_eval.json tồn tại.
- Có 4 ảnh chụp giao diện (hoặc lý do nếu không chụp được).

## Báo cáo
1. Latency p50/p95 theo mode (text, image) trên 22.417 màn hình
2. Bảng chatbot_eval: độ chính xác chọn tool, tham số hợp lệ, bám sát, latency, token, chi phí
3. 2 transcript tiêu biểu (1 tốt, 1 lỗi) + nhận xét
4. Kết quả Image→Image cùng app (B-32 vs L-14 vs ngẫu nhiên)
5. Bootstrap CI (bảng) + kết luận hiệu Weighted − L-14 có ý nghĩa không
6. Danh sách ảnh chụp giao diện
7. Lỗi/cảnh báo/sai khác so với spec
