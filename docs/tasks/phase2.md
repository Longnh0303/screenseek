# TASK SPEC — ScreenSeek Phase 2: Index, tìm kiếm lai, đánh giá, phân cụm

## Bối cảnh
Phase 1 đã xong: SQLite `data/db/screenseek.db` có 22.417 màn hình (train 15.743 / val 2.364 /
test 4.310), ảnh ở data/images (cạnh dài 1024), ảnh semantic ở data/images_semantic.
Cột `ui_text` lấy từ view hierarchy. Mỗi màn hình có 5 caption. GPU RTX 3060 12GB.
Phase này xây lõi truy hồi: BM25 (từ vựng), CLIP (ngữ nghĩa thị giác), Hybrid (RRF),
kèm đánh giá định lượng và phân cụm. KHÔNG làm chatbot/UI (để Phase 3).

## Bước 0 — Sửa nhỏ từ Phase 1
- Thêm cột `category`, `play_store_name` vào bảng screens (lấy từ parquet), cùng cột
  `cluster_id INTEGER` (NULL, sẽ điền ở Bước 6). Migration idempotent.
- vh_parser: thêm loại component `Layout` cho class hoặc ancestors chứa "Layout" hoặc
  "ViewGroup" (LinearLayout, FrameLayout, RelativeLayout, ConstraintLayout, ...).
  Chạy lại build, cập nhật docs/data_stats.md và component_distribution.png. Cập nhật test.

## Bước 1 — CLIP embedding (src/screenseek/embed.py, scripts/03_embed.py)
- open_clip, model chính: `ViT-B-32` / `laion2b_s34b_b79k`. Ablation: `ViT-L-14` /
  `laion2b_s32b_b82k`.
- Tiền xử lý ảnh: PAD thành hình vuông (nền trắng) rồi resize về kích thước input của model.
  KHÔNG dùng center-crop mặc định (ảnh UI dọc sẽ bị mất đầu/cuối). Ablation: thêm 1 lần
  chạy center-crop chỉ với ViT-B-32.
- Encode toàn bộ 22.417 ảnh màn hình + 22.417 ảnh semantic (chỉ ViT-B-32 pad), fp16 trên
  GPU, batch lớn. Chuẩn hoá L2. Lưu `data/emb/{model_tag}_{variant}.npy` (float32)
  + `..._ids.npy` (screen_id theo đúng thứ tự).
- Hàm encode_text(list[str]) và encode_image(PIL) dùng chung cho tìm kiếm.

## Bước 2 — Chỉ mục FAISS (src/screenseek/index.py)
- `IndexFlatIP` (chính xác) cho mỗi bộ embedding; ánh xạ vị trí → screen_id.
  Lưu ở data/index/.
- So sánh nhanh `IndexHNSWFlat` (M=32) với Flat trên tập test: recall@10 so với Flat,
  thời gian tìm trung bình (ms/truy vấn), dung lượng. Ghi vào kết quả.

## Bước 3 — BM25 (src/screenseek/lexical.py)
- rank_bm25 BM25Okapi trên văn bản = `ui_text` + `play_store_name`.
  **TUYỆT ĐỐI KHÔNG đưa caption vào index** (caption là truy vấn đánh giá → rò rỉ).
- Tokenize: lowercase, tách từ bằng regex `[a-z0-9]+`, bỏ stopword tiếng Anh
  (danh sách ngắn tự định nghĩa), bỏ token dài 1 ký tự. Áp dụng cùng một tokenizer cho truy vấn.

## Bước 4 — Tìm kiếm lai (src/screenseek/search.py)
- RRF: score(d) = Σ_m 1/(k + rank_m(d)), k = 60, mỗi phương pháp lấy top-100.
- Biến thể 2: Weighted score fusion: chuẩn hoá min-max điểm từng phương pháp trên top-100,
  score = α·CLIP + (1−α)·BM25. Chọn α ∈ {0, 0.1, …, 1} trên **split val**, báo cáo trên test.

- Class `SearchEngine` (load một lần), API cho Phase 3:
  - `search_text(query, k=10, mode="hybrid"|"bm25"|"clip", gallery="all"|"test",
     category=None, app=None) -> list[dict]`
  - `search_image(image, k=10, ...) -> list[dict]`
  - Mỗi kết quả: screen_id, score, rank, rank_bm25, rank_clip, caption_main, app,
    category, image_path. Bộ lọc category/app: lấy dư (top-500) rồi lọc.
- `scripts/search_cli.py "login screen with google button" --mode hybrid -k 5`.

## Bước 5 — Đánh giá (eval/run_eval.py)
- Giao thức Text→Image: gallery = 4.310 màn hình test; truy vấn = toàn bộ 5 caption mỗi màn
  hình (21.550 truy vấn); đáp án đúng = màn hình chứa caption đó.
  Metric: Recall@1/5/10, MRR, Median Rank.
- So sánh: BM25 | CLIP B-32 (pad) | CLIP B-32 (crop) | CLIP L-14 (pad) |
  Hybrid RRF (BM25 + CLIP tốt nhất) | Weighted fusion (α tối ưu theo val).
- Image→Image: truy vấn = ảnh semantic của màn hình test, gallery = ảnh chụp test (CLIP B-32
  pad). Metric: R@1/5/10, MRR.
- Phân tích:
  - (a) R@10 của BM25, CLIP, Hybrid theo 10 category nhiều màn hình nhất;
  - (b) R@10 nhóm màn hình có ui_text rỗng/ngắn (<50 ký tự) so với dài;
  - (c) 3 ví dụ CLIP đúng mà BM25 sai và 3 ví dụ ngược lại (truy vấn, hạng, lý do dự đoán).
- Lưu eval/results/*.json + docs/eval_results.md (bảng Markdown, tiếng Việt).
- Hình (tiếng Việt, DejaVu Sans, 300 dpi, report/figures/): recall_at_k.png (cột nhóm theo
  phương pháp), alpha_sweep_val.png, recall_by_category.png.

## Bước 6 — Phân cụm (scripts/06_cluster.py)
- K-means (seed 42, n_init=10) trên embedding ảnh CLIP B-32 pad của cả 22.417 màn hình;
  K ∈ {6, 8, 10, 12, 15, 20}, chọn K theo silhouette (tính trên mẫu 5.000). Ghi `cluster_id` vào DB.
- Mô tả cụm: 10 từ TF-IDF nổi bật nhất từ caption của cụm, 3 component phổ biến nhất,
  3 category phổ biến nhất. Gợi ý tên cụm ngắn bằng tiếng Việt (tự đặt từ các từ khoá).
- Hình: silhouette_vs_k.png; tsne_clusters.png (t-SNE trên mẫu 5.000, tô màu theo cụm,
  chú thích tên cụm); cluster_montage.png (mỗi cụm 1 hàng × 6 ảnh đại diện gần tâm nhất).
- Ghi docs/clusters.md.

## Quy tắc
- Tuân thủ AGENTS.md (tiếng Việt cho docs/docstring/biểu đồ; tên code tiếng Anh).
- Mọi tham số nằm trong configs/config.yaml. Cache embedding/index: chạy lại không encode lại.
- Unit test: RRF (ví dụ tay), weighted fusion, tokenizer, bộ lọc của search_text,
  hàm tính Recall@K/MRR (ví dụ tay).
- Cập nhật AGENTS.md (kiến trúc + Phase log) và README (lệnh chạy từng bước).

## Tiêu chí nghiệm thu
- `python scripts/03_embed.py`, `python eval/run_eval.py`, `python scripts/06_cluster.py`
  chạy trọn vẹn; pytest pass.
- docs/eval_results.md có đủ bảng so sánh 6 phương pháp + Image→Image + phân tích (a)(b)(c).
- search_cli trả về kết quả hợp lý cho: "login screen with google button",
  "shopping cart with checkout button", "settings page with toggle switches".
- Đủ 6 hình + docs/clusters.md.

## Báo cáo
1. Thay đổi ở Bước 0 + phân bố component mới (top 10)
2. Thời gian encode từng model; kích thước file embedding/index
3. Bảng Text→Image đầy đủ (R@1/5/10, MRR, MedR) + α tối ưu
4. Bảng Image→Image + so sánh Flat và HNSW (recall@10, ms/truy vấn, MB)
5. Kết quả phân tích (a)(b)(c), tóm tắt
6. K được chọn, silhouette, bảng tên cụm + từ khoá
7. Top-5 kết quả (caption_main + app) cho 3 truy vấn demo; lỗi/cảnh báo/sai khác so với spec
