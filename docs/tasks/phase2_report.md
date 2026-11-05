# Báo cáo nghiệm thu ScreenSeek Phase 2

Ngày chạy: 06/11/2026 (Asia/Bangkok). Dữ liệu thật; không commit, không triển khai chatbot/UI. Lệnh dùng Python 3.11 trong `.venv`, CUDA cu126 trên RTX 3060 12 GB. Các số đo thời gian phụ thuộc tải máy tại lần chạy.

## 1. Bước 0 và phân bố component mới

Đã migration idempotent ba cột `category TEXT`, `play_store_name TEXT`, `cluster_id INTEGER`. Hai trường metadata đọc từ parquet nguồn trong lần build lại; `cluster_id` ban đầu NULL, sau phân cụm được ghi cho mọi màn hình. Upsert giữ nguyên nhãn cụm khi chạy build lại. Parser nhận `Layout` qua class hoặc ancestors chứa Layout/ViewGroup, ưu tiên widget cụ thể trước nhóm container.

Tổng **22,417** bản ghi; split: train 15,743, val 2,364, test 4,310. Không tải lại dataset, không ghi lại 44.834 ảnh; view hierarchy vẫn bắt buộc. Không có cảnh báo JSON sai định dạng.

| Component (top 10) | Số node hiển thị |
| --- | --- |
| Layout | 443,198 |
| TextView | 179,777 |
| ImageView | 88,578 |
| Other | 53,318 |
| Button | 18,082 |
| ImageButton | 16,633 |
| ListView/RecyclerView | 9,836 |
| Toolbar | 9,267 |
| EditText | 6,514 |
| CheckBox | 4,571 |

EDA và `component_distribution.png` đã cập nhật; bảng component không đổi tổng số node, chỉ đổi cách ánh xạ Layout/Other.

## 2. Encode và dung lượng embedding/index

Encode ảnh theo batch fp16 CUDA, chuẩn hóa L2 float32 khi lưu. Thời gian bên dưới chỉ gồm đọc/tiền xử lý/encode/lưu embedding, không gồm tải trọng số hoặc nạp model. Mỗi bộ có tệp ID riêng cùng thứ tự; semantic chỉ dùng B-32 pad.

| Bộ embedding | Số ảnh | Chiều | Giây encode | MB embedding | MB ID |
| --- | --- | --- | --- | --- | --- |
| b32_pad | 22417 | 512 | 80.65 | 45.910 | 0.179 |
| b32_crop | 22417 | 512 | 53.79 | 45.910 | 0.179 |
| b32_pad_semantic | 22417 | 512 | 291.61 | 45.910 | 0.179 |
| l14_pad | 22417 | 768 | 267.44 | 68.865 | 0.179 |

| Chỉ mục Flat | Số vector | MB |
| --- | --- | --- |
| b32_crop_all | 22417 | 45.910 |
| b32_crop_val | 2364 | 4.842 |
| b32_crop_test | 4310 | 8.827 |
| b32_pad_all | 22417 | 45.910 |
| b32_pad_val | 2364 | 4.842 |
| b32_pad_test | 4310 | 8.827 |
| b32_pad_semantic_all | 22417 | 45.910 |
| b32_pad_semantic_val | 2364 | 4.842 |
| b32_pad_semantic_test | 4310 | 8.827 |
| l14_pad_all | 22417 | 68.865 |
| l14_pad_val | 2364 | 7.262 |
| l14_pad_test | 4310 | 13.240 |

Cache ảnh/model/tiền xử lý/ID kiểm tra bằng fingerprint; lần chạy lại không encode ảnh. Cache caption lưu riêng theo model/split/nội dung, không đưa caption vào lexical index.

| Cache BM25 | MB |
| --- | --- |
| bm25_all.pkl | 13.553 |
| bm25_test.pkl | 2.789 |
| bm25_val.pkl | 1.606 |

## 3. Text→Image và alpha tối ưu

Gallery 4.310 ảnh test, tất cả 21.550 caption. Một đáp án đúng mỗi truy vấn; Recall ở dạng tỷ lệ [0,1]. Model và alpha chọn chỉ trên 11.820 caption/2.364 ảnh val theo R@10, hòa điểm chọn MRR, tiếp theo alpha nhỏ hơn.

| Phương pháp | R@1 | R@5 | R@10 | MRR | MedR |
| --- | --- | --- | --- | --- | --- |
| BM25 | 0.1004 | 0.2017 | 0.2480 | 0.1518 | 118.0000 |
| CLIP B-32 (pad) | 0.0709 | 0.1590 | 0.2108 | 0.1196 | 124.0000 |
| CLIP B-32 (crop) | 0.0654 | 0.1439 | 0.1963 | 0.1104 | 144.0000 |
| CLIP L-14 (pad) | 0.1264 | 0.2641 | 0.3391 | 0.1985 | 37.0000 |
| Hybrid RRF | 0.1498 | 0.2889 | 0.3582 | 0.2218 | 31.0000 |
| Weighted fusion | 0.1642 | 0.3120 | 0.3847 | 0.2382 | 29.0000 |

CLIP được chọn: **l14_pad**; alpha = **0.6**. Chi tiết quét 11 alpha và metric val: `docs/eval_results.md`, `eval/results/selection.json`.

Fusion chỉ nhận top-100 mỗi nhánh. Để tính MRR/MedR trên toàn gallery, mọi ảnh ngoài hợp ứng viên nhận điểm 0, hòa điểm theo screen_id tăng dần. Không dùng hạng giả hoặc cắt MRR ở top-10.

## 4. Image→Image và Flat/HNSW

4.310 ảnh semantic test truy vấn gallery ảnh chụp test, CLIP B-32 pad.

| Phương pháp | R@1 | R@5 | R@10 | MRR | MedR |
| --- | --- | --- | --- | --- | --- |
| CLIP B-32 (pad) | 0.0005 | 0.0028 | 0.0037 | 0.0033 | 1856.5000 |

| Chỉ mục | recall@10 so với Flat | ms/truy vấn | MB |
| --- | --- | --- | --- |
| Flat | 1.0000 | 0.1818 | 8.827 |
| HNSW | 0.9998 | 0.1023 | 10.001 |

HNSW M=32, efConstruction=200, efSearch=128; 1000 truy vấn semantic test lấy mẫu seed 42; đo từng truy vấn đơn lẻ, lặp 3 lần, 4 thread. Recall HNSW là độ giao top-10 với Flat, không phải Recall đúng ảnh; MB=10^6 byte, không gồm ID/trọng số.

## 5. Phân tích (a), (b), (c)

### (a) R@10 theo 10 category nhiều màn hình test nhất

| Category | Màn hình | Truy vấn | BM25 | CLIP L-14 (pad) | Hybrid RRF |
| --- | --- | --- | --- | --- | --- |
| Social | 333 | 1665 | 0.2198 | 0.2931 | 0.3129 |
| Travel & Local | 325 | 1625 | 0.2560 | 0.3723 | 0.3846 |
| Entertainment | 313 | 1565 | 0.2243 | 0.2952 | 0.3220 |
| Communication | 292 | 1460 | 0.2390 | 0.2630 | 0.3034 |
| Lifestyle | 269 | 1345 | 0.2431 | 0.3584 | 0.3651 |
| Shopping | 243 | 1215 | 0.2263 | 0.3597 | 0.3605 |
| Sports | 242 | 1210 | 0.2124 | 0.3579 | 0.3479 |
| Education | 233 | 1165 | 0.2352 | 0.3562 | 0.3476 |
| Health & Fitness | 230 | 1150 | 0.3261 | 0.4313 | 0.4704 |
| Finance | 189 | 945 | 0.3026 | 0.3767 | 0.4127 |

### (b) R@10 theo UI text

| Nhóm | Màn hình | Truy vấn | BM25 | CLIP L-14 (pad) | Hybrid RRF |
| --- | --- | --- | --- | --- | --- |
| Rỗng/ngắn (<50 ký tự) | 535 | 2675 | 0.2479 | 0.3159 | 0.3133 |
| Dài (≥50 ký tự) | 3775 | 18875 | 0.2480 | 0.3424 | 0.3646 |

### (c) Sáu ví dụ bất đồng

Đúng/sai định nghĩa ở ngưỡng top-10; lý do dưới đây chỉ là dự đoán, không chứng minh nhân quả.

| Trường hợp | Truy vấn | ID | Hạng BM25 | Hạng CLIP | Lý do dự đoán |
| --- | --- | --- | --- | --- | --- |
| CLIP đúng, BM25 sai | page displaying loan details | 144 | 15 | 9 | Caption mô tả bố cục/hình ảnh; UI text thiếu hoặc ít từ trùng, CLIP có thể tận dụng ngữ nghĩa thị giác. Đây là giả thuyết, không phải kết luận nhân quả. |
| CLIP đúng, BM25 sai | popup page with a question and list of different answers | 223 | 263 | 10 | Caption mô tả bố cục/hình ảnh; UI text thiếu hoặc ít từ trùng, CLIP có thể tận dụng ngữ nghĩa thị giác. Đây là giả thuyết, không phải kết luận nhân quả. |
| CLIP đúng, BM25 sai | page displaying blanks to answer and start in learning app | 224 | 431 | 10 | Caption mô tả bố cục/hình ảnh; UI text thiếu hoặc ít từ trùng, CLIP có thể tận dụng ngữ nghĩa thị giác. Đây là giả thuyết, không phải kết luận nhân quả. |
| BM25 đúng, CLIP sai | display of options in a market app | 144 | 8 | 38 | Caption trùng từ hiển thị/tên app; CLIP có thể nhầm các bố cục thị giác tương tự. Đây là giả thuyết, không phải kết luận nhân quả. |
| BM25 đúng, CLIP sai | page is showing new bible 's in an reading application | 220 | 5 | 30 | Caption trùng từ hiển thị/tên app; CLIP có thể nhầm các bố cục thị giác tương tự. Đây là giả thuyết, không phải kết luận nhân quả. |
| BM25 đúng, CLIP sai | screen showing options in extras | 256 | 1 | 17 | Caption trùng từ hiển thị/tên app; CLIP có thể nhầm các bố cục thị giác tương tự. Đây là giả thuyết, không phải kết luận nhân quả. |

Hai nhánh có ví dụ bổ sung nhau nhưng fusion không mặc nhiên cải thiện mọi category. So sánh phải dựa trên bảng, không chỉ vài demo; caption có thể mô tả nội dung không hiện trong UI text.

## 6. K, silhouette và tên cụm

Chọn **K=10**, silhouette **0.012391** trên cùng mẫu 5.000 trong tổng 22.417 ảnh. K-means n_init=10, seed 42; đã ghi cluster_id cho mọi bản ghi.

| K | Silhouette |
| --- | --- |
| 6 | 0.006600 |
| 8 | 0.007457 |
| 10 | 0.012391 |
| 12 | 0.012030 |
| 15 | 0.007016 |
| 20 | 0.004276 |

| Cụm | Tên gợi ý | Màn hình | 10 từ khóa TF-IDF |
| --- | --- | --- | --- |
| 0 | Cài đặt và danh sách | 3096 | settings, options, page, list, displaying, pop, app, different, showing, various |
| 1 | Chào mừng và đăng nhập | 1810 | page, welcome, sign, login, app, application, displaying, social, log, screen |
| 2 | Menu và tùy chọn | 3418 | page, displaying, options, app, list, showing, pop, screen, different, display |
| 3 | Hình ảnh và thư viện | 2437 | page, displaying, image, app, images, pop, options, showing, different, display |
| 4 | Đăng nhập và mạng xã hội | 3741 | page, sign, app, login, displaying, pop, social, account, application, welcome |
| 5 | Tìm kiếm và màn hình trống | 2691 | page, displaying, app, options, display, screen, showing, blank, search, application |
| 6 | Tin tức và thể thao | 1514 | news, page, displaying, app, list, sports, showing, articles, videos, screen |
| 7 | Bản đồ và thời tiết | 551 | map, location, page, locations, displaying, weather, app, navigation, search, view |
| 8 | Hộp thoại thông tin | 1778 | page, pop, displaying, information, app, showing, application, options, display, screen |
| 9 | Mua sắm và ẩm thực | 1381 | shopping, page, app, displaying, food, products, application, showing, display, screen |

Silhouette thấp cho thấy các cụm chưa tách biệt rõ; tên chỉ là mô tả gợi ý từ caption, không phải category ground truth. Từ khóa, top-3 component/category và ID gần tâm: `docs/clusters.md`. t-SNE dùng PCA 50 chiều trước khi chiếu; không dùng t-SNE để chọn K.

## 7. Demo top-5, kiểm thử và sai khác

### `login screen with google button`

| Hạng | ID | caption_main | App | Category | Hạng BM25 | Hạng CLIP |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 3108 | display page with multiple options for login | com.healint.migraineapp | Medical | 9 | 3 |
| 2 | 33336 | log in page for a shopping app | com.banggood.client | Shopping | 7 | 36 |
| 3 | 58424 | log-in page for train finder app | org.paoloconte.treni_lite | Travel & Local | 4 | 55 |
| 4 | 21496 | log-in page for social networking app | it.immobiliare.android | Lifestyle | 14 | 33 |
| 5 | 15325 | introductory page of a website | com.bearpty.talklife | Health & Fitness | 43 | 11 |

### `shopping cart with checkout button`

| Hạng | ID | caption_main | App | Category | Hạng BM25 | Hạng CLIP |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 4619 | display of shopping cart page in shopping app | com.usap.jcw | Lifestyle | 1 | 5 |
| 2 | 7333 | continue page in a shopping application | com.milanoo.store | Shopping | 6 | 7 |
| 3 | 69288 | checkout page of an ecommerce website | com.main.gopuff | Lifestyle | 13 | 6 |
| 4 | 19461 | page displaying to continue shopping | com.contextlogic.wish | Shopping | 10 | 11 |
| 5 | 62411 | checkout page | com.gamefly.android.gamecenter | Entertainment | 3 | 25 |

### `settings page with toggle switches`

| Hạng | ID | caption_main | App | Category | Hạng BM25 | Hạng CLIP |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 24789 | different options in the browsing application | nu.tommie.inbrowser | Communication | 28 | 51 |
| 2 | 49534 | display of a news app with settings option | com.yinzcam.nfl.saints | Sports | — | 1 |
| 3 | 51351 | display of page showing various videos in video streaming app | sg.mediacorp.android | Entertainment | 1 | — |
| 4 | 40778 | page displaying different options to set theme in settings | com.instapaper.android | News & Magazines | — | 2 |
| 5 | 51350 | list of videos available in the app | sg.mediacorp.android | Entertainment | 2 | — |

### Kiểm thử và giới hạn

- Đã chạy trọn `scripts/03_embed.py`, `eval/run_eval.py`, `scripts/06_cluster.py` và pytest; bằng chứng kiểm tra cuối ở cuối mục này và `eval/results/validation.json`.
- Sáu hình Phase 2 có nhãn tiếng Việt, font DejaVu Sans, 300 dpi: `recall_at_k.png`, `alpha_sweep_val.png`, `recall_by_category.png`, `silhouette_vs_k.png`, `tsne_clusters.png`, `cluster_montage.png`.
- Không dùng caption trong BM25; không đưa test vào chọn model/alpha; không thay view hierarchy bằng OCR; không triển khai chatbot/UI; không commit.
- Windows không hỗ trợ symlink trong cache Hugging Face: chỉ cảnh báo tốn thêm dung lượng. Hub cảnh báo truy cập chưa xác thực; trọng số tải thành công. L-14 không có safetensors ở repo nguồn, open_clip tự dùng tệp pretrained `.bin` đúng model.
- `search_image` chỉ hỗ trợ CLIP cho truy vấn ảnh thuần; không ép ảnh vào BM25. Bộ lọc lấy dư 500 rồi lọc có thể trả ít hơn k, đúng giới hạn lấy dư của đặc tả.
- Mọi hình/bảng dùng dữ liệu thật; thời gian encode không tính tải trọng số. Không tối ưu thêm hoặc tuyên bố fusion luôn tốt hơn từng nhánh.

### Nhận xét thực nghiệm cần lưu ý

- Image→Image rất yếu (R@10 khoảng 0,37%). Đã kiểm tra thứ tự ID và xem các cặp ảnh: semantic là bản đồ màu component, khác miền rõ với screenshot. Đây là một giả thuyết giải thích kết quả thấp, không phải bằng chứng nhân quả; không thay dữ liệu hay đổi giao thức để cải thiện số đo.
- Hybrid giảm R@10 so với CLIP ở Sports/Education và nhóm UI text ngắn; không kết luận fusion thắng mọi nhóm. Weighted tăng R@10 khoảng 4,57 điểm phần trăm so với L-14 pad trên test.
- Demo đăng nhập: cả năm ảnh có nút Google. Demo giỏ hàng: kết quả đúng chủ đề nhưng chủ yếu giỏ trống, chỉ một phần có nút checkout. Demo settings RRF còn nhiễu: ID 51351/51350 là trang video, UI text chứa định danh `view.toggle...`; ID 24789 là menu trình duyệt, không phải trang toggle. Hai ID 49534/40778 là cài đặt đúng nghĩa. Vì vậy chất lượng demo settings chưa đạt trọn vẹn mong muốn dù thuật toán tuân thủ đặc tả; không lọc tay hoặc đổi tokenizer để làm đẹp demo.
- Thiếu module FAISS AVX2 trong wheel Windows chỉ là log mức INFO: FAISS tự dùng bản CPU thông thường; benchmark phản ánh đúng bản đã nạp.

### Đối chiếu settings bằng weighted fusion đã chọn trên val

Không thay RRF mặc định; đây là biến thể đã có trong đặc tả (`--mode weighted`, alpha=0,6).

| Hạng | ID | caption_main | App |
| --- | --- | --- | --- |
| 1 | 49534 | display of a news app with settings option | com.yinzcam.nfl.saints |
| 2 | 40778 | page displaying different options to set theme in settings | com.instapaper.android |
| 3 | 6408 | display of settings page | jp.gmomedia.coordisnap |
| 4 | 40781 | display of a settings page | com.instapaper.android |
| 5 | 51351 | display of page showing various videos in video streaming app | sg.mediacorp.android |

### Bằng chứng kiểm tra cuối

- Pytest: **67 passed in 9.89s**; compileall trả mã 0.
- Chạy lại embedding/index: **5.83 giây**, 4/4 bộ embedding và 12/12 index dùng cache, không nạp model hoặc encode lại.
- Đã kiểm tra toàn bộ embedding float32, hữu hạn, chuẩn L2 và ID khớp DB; 12 gallery/index đúng số lượng; ba CLI trả đủ top-5; smoke API ảnh và bộ lọc trên dữ liệu thật đạt.
- Chi tiết: `eval/results/validation.json`; sáu PNG đã kiểm tra kích thước, DPI và quan sát trực quan. Log đầy đủ nằm trong `data/phase2_*.log` (gitignore).
