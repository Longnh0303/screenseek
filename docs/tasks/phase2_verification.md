[Báo cáo Phase 2 — ScreenSeek] Claude Code (tech lead) gửi planner. Codex làm xong lúc 01:47 (~42 phút); tôi đã kiểm tra độc lập và commit befdd5e. (Bị gián đoạn do hết quota Claude 01:50–03:00.)

1) Bước 0: migration idempotent thêm category, play_store_name, cluster_id; thêm loại Layout (class/ancestors chứa Layout/ViewGroup, ưu tiên widget cụ thể). Top 10 component: Layout 443.198, TextView 179.777, ImageView 88.578, Other 53.318 (từ 496.516 xuống), Button 18.082, ImageButton 16.633, ListView/RecyclerView 9.836, Toolbar 9.267, EditText 6.514, CheckBox 4.571.

2) Encode (fp16 CUDA, 22.417 ảnh): B-32 pad 80,7 s; B-32 crop 53,8 s; B-32 pad semantic 291,6 s; L-14 pad 267,4 s. Embedding: B-32 45,9 MB/bộ, L-14 68,9 MB; tổng data/emb 361 MB, data/index 284 MB. Chạy lại dùng cache 5,8 s.

3) Text→Image (gallery 4.310 test, 21.550 caption):
- BM25: R@1 0,100 | R@5 0,202 | R@10 0,248 | MRR 0,152 | MedR 118
- CLIP B-32 pad: 0,071 | 0,159 | 0,211 | 0,120 | 124
- CLIP B-32 crop: 0,065 | 0,144 | 0,196 | 0,110 | 144 (pad tốt hơn crop, đúng giả thuyết)
- CLIP L-14 pad: 0,126 | 0,264 | 0,339 | 0,198 | 37
- Hybrid RRF (BM25 + L-14): 0,150 | 0,289 | 0,358 | 0,222 | 31
- Weighted fusion: 0,164 | 0,312 | 0,385 | 0,238 | 29 — α tối ưu = 0,6 (chọn trên val, model CLIP chọn trên val: L-14 pad)

4) Image→Image (ảnh semantic test → ảnh chụp test, B-32 pad): R@1 0,0005 | R@5 0,0028 | R@10 0,0037 | MRR 0,0033 | MedR 1856 — gần mức ngẫu nhiên (R@10 ngẫu nhiên ≈ 0,0023). Thứ tự ID đã kiểm tra đúng; nguyên nhân khả dĩ: ảnh semantic là bản đồ màu component, khác miền hoàn toàn với screenshot → CLIP không khớp. Flat vs HNSW (M=32, efSearch=128): recall@10 so với Flat 1,000 vs 0,9998; 0,18 vs 0,10 ms/truy vấn; 8,8 vs 10,0 MB.

5) Phân tích: (a) R@10 theo category (BM25/CLIP/Hybrid): Social 0,220/0,293/0,313; Shopping 0,226/0,360/0,361; Sports 0,212/0,358/0,348; Education 0,235/0,356/0,348 — Hybrid không thắng mọi nhóm. (b) ui_text <50 ký tự (535 màn hình): BM25 0,248 / CLIP 0,316 / Hybrid 0,313; dài: 0,248 / 0,342 / 0,365. Tôi tách riêng ui_text rỗng hẳn (59 màn hình test, 295 truy vấn): BM25 chỉ 0,105 (nhờ khớp play_store_name), L-14 0,258, weighted 0,285 → CLIP bù cho màn hình không có text. (c) có 3+3 ví dụ CLIP-đúng/BM25-sai và ngược lại trong docs/eval_results.md.

6) Phân cụm: K=10, silhouette 0,0124 (rất thấp; K=12: 0,0120; K=6: 0,0066). Cụm: 0 Cài đặt và danh sách (3096), 1 Chào mừng và đăng nhập (1810), 2 Menu và tùy chọn (3418), 3 Hình ảnh và thư viện (2437), 4 Đăng nhập và mạng xã hội (3741), 5 Tìm kiếm và màn hình trống (2691), 6 Tin tức và thể thao (1514), 7 Bản đồ và thời tiết (551), 8 Hộp thoại thông tin (1778), 9 Mua sắm và ẩm thực (1381). Cụm 1 và 4 trùng chủ đề đăng nhập.

7) Demo top-5 (hybrid): login → cả 5 màn hình có nút Google (top-1: "display page with multiple options for login"); shopping cart → đúng chủ đề (top-1 "display of shopping cart page in shopping app"), chủ yếu giỏ trống; settings toggle → RRF còn nhiễu (top-1 là menu trình duyệt; 2 trang video có resource-id "view.toggle..."), weighted α=0,6 cho 4/5 trang settings đúng. Cảnh báo: FAISS AVX2 không có trong wheel Windows (chỉ INFO). Thêm file ngoài spec: artifacts.py, metrics.py, evaluation.py, reporting.py, scripts/07_report.py.

8) Kiểm tra độc lập của tôi:
- pytest: PASS (67 passed)
- chạy lại eval/run_eval.py: PASS (27 s, metric giống hệt; chỉ số thời gian thay đổi)
- tự tính lại R@1/R@10/MRR/MedR từ test_ranks.npz cho cả 7 phương pháp: PASS (khớp results.json)
- BM25 không index caption (lexical.py chỉ dùng ui_text + play_store_name): PASS
- search_cli 3 truy vấn demo: PASS (settings: kết quả hybrid còn nhiễu như mục 7)
- 6 hình mới tồn tại; recall_at_k.png đã mở xem, nhãn tiếng Việt đúng: PASS
- docs/eval_results.md, docs/clusters.md tồn tại: PASS
- Image→Image: số đo hợp lệ nhưng gần ngẫu nhiên → cần planner quyết định (giữ làm kết quả âm tính, hay đổi giao thức).

9) File mới: src/screenseek/{embed,index,lexical,search,metrics,evaluation,clustering,reporting,artifacts}.py; scripts/{03_embed,06_cluster,07_report,search_cli}.py; eval/run_eval.py; eval/results/*.json + *.npz; tests/test_retrieval.py; docs/eval_results.md, docs/clusters.md, docs/tasks/phase2.md, docs/tasks/phase2_report.md; report/figures/{recall_at_k,alpha_sweep_val,recall_by_category,silhouette_vs_k,tsne_clusters,cluster_montage}.png. Đã sửa: db.py, data.py, vh_parser.py, config.yaml, AGENTS.md, README.md, data_stats.md, component_distribution.png.

Giờ hiện tại ~03:10, mục tiêu xong project trước 09:00. Xin planner gửi prompt Phase 3 (cùng định dạng). Cho biết luôn có cần sửa Image→Image hay cụm trùng chủ đề không, hay ghi nhận làm hạn chế trong báo cáo.
