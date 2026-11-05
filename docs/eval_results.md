# Kết quả đánh giá Phase 2

## Giao thức

Gallery test gồm 4.310 màn hình; toàn bộ 21.550 caption là truy vấn độc lập, một đáp án đúng mỗi truy vấn. Caption không tham gia BM25 (chỉ UI text + play_store_name). Gallery val độc lập gồm 2.364 màn hình/11.820 caption. ID tăng dần là quy tắc hòa điểm.

BM25 và CLIP tính hạng đầy đủ trên gallery. Fusion chỉ tính điểm từ top-100 mỗi nhánh; mọi ảnh ngoài hợp ứng viên có điểm 0. Khi tính MRR/MedR, danh sách được mở rộng toàn gallery, hòa điểm theo screen_id tăng dần. Nhờ đó mọi đáp án có hạng chính xác trong thứ tự toàn gallery của phép fusion top-100; không gán hạng giả hoặc cắt MRR ở top-10.

## Text→Image

| Phương pháp | R@1 | R@5 | R@10 | MRR | MedR |
| --- | --- | --- | --- | --- | --- |
| BM25 | 0.1004 | 0.2017 | 0.2480 | 0.1518 | 118.0000 |
| CLIP B-32 (pad) | 0.0709 | 0.1590 | 0.2108 | 0.1196 | 124.0000 |
| CLIP B-32 (crop) | 0.0654 | 0.1439 | 0.1963 | 0.1104 | 144.0000 |
| CLIP L-14 (pad) | 0.1264 | 0.2641 | 0.3391 | 0.1985 | 37.0000 |
| Hybrid RRF | 0.1498 | 0.2889 | 0.3582 | 0.2218 | 31.0000 |
| Weighted fusion | 0.1642 | 0.3120 | 0.3847 | 0.2382 | 29.0000 |

Model CLIP chọn chỉ trên val theo R@10: **l14_pad**. Alpha tối ưu: **0.6** (hòa R@10 chọn MRR lớn hơn, sau đó alpha nhỏ hơn). Không chọn model/alpha trên test.

### Quét alpha trên val

| α | R@10 | MRR |
| --- | --- | --- |
| 0 | 0.2931 | 0.1827 |
| 0.1 | 0.3129 | 0.2009 |
| 0.2 | 0.3368 | 0.2185 |
| 0.3 | 0.3666 | 0.2364 |
| 0.4 | 0.4052 | 0.2565 |
| 0.5 | 0.4400 | 0.2737 |
| 0.6 | 0.4525 | 0.2796 |
| 0.7 | 0.4446 | 0.2749 |
| 0.8 | 0.4317 | 0.2648 |
| 0.9 | 0.4167 | 0.2527 |
| 1 | 0.4055 | 0.2392 |

## Image→Image

Truy vấn là 4.310 ảnh semantic test; gallery là ảnh chụp test, CLIP B-32 pad; dùng toàn bộ gallery để tính hạng.

| Phương pháp | R@1 | R@5 | R@10 | MRR | MedR |
| --- | --- | --- | --- | --- | --- |
| CLIP B-32 (pad) | 0.0005 | 0.0028 | 0.0037 | 0.0033 | 1856.5000 |

## Flat và HNSW

Đo 1000 truy vấn semantic test, từng truy vấn đơn lẻ, 4 thread; recall@10 là độ giao top-10 với Flat, không phải Recall đúng màn hình. MB dùng 10^6 byte, chỉ gồm index.

| Chỉ mục | recall@10 so với Flat | ms/truy vấn | MB |
| --- | --- | --- | --- |
| Flat | 1.0000 | 0.1818 | 8.83 |
| HNSW | 0.9998 | 0.1023 | 10.00 |

## (a) Theo 10 category nhiều màn hình test nhất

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

## (b) Theo độ dài UI text

| Nhóm | Màn hình | Truy vấn | BM25 | CLIP L-14 (pad) | Hybrid RRF |
| --- | --- | --- | --- | --- | --- |
| Rỗng/ngắn (<50 ký tự) | 535 | 2675 | 0.2479 | 0.3159 | 0.3133 |
| Dài (≥50 ký tự) | 3775 | 18875 | 0.2480 | 0.3424 | 0.3646 |

## (c) Ví dụ bổ sung giữa hai nhánh

| Trường hợp | Truy vấn | ID | Hạng BM25 | Hạng CLIP | Từ trùng | Lý do dự đoán |
| --- | --- | --- | --- | --- | --- | --- |
| CLIP đúng, BM25 sai | page displaying loan details | 144 | 15 | 9 | loan | Caption mô tả bố cục/hình ảnh; UI text thiếu hoặc ít từ trùng, CLIP có thể tận dụng ngữ nghĩa thị giác. Đây là giả thuyết, không phải kết luận nhân quả. |
| CLIP đúng, BM25 sai | popup page with a question and list of different answers | 223 | 263 | 10 |  | Caption mô tả bố cục/hình ảnh; UI text thiếu hoặc ít từ trùng, CLIP có thể tận dụng ngữ nghĩa thị giác. Đây là giả thuyết, không phải kết luận nhân quả. |
| CLIP đúng, BM25 sai | page displaying blanks to answer and start in learning app | 224 | 431 | 10 | start | Caption mô tả bố cục/hình ảnh; UI text thiếu hoặc ít từ trùng, CLIP có thể tận dụng ngữ nghĩa thị giác. Đây là giả thuyết, không phải kết luận nhân quả. |
| BM25 đúng, CLIP sai | display of options in a market app | 144 | 8 | 38 | market, options | Caption trùng từ hiển thị/tên app; CLIP có thể nhầm các bố cục thị giác tương tự. Đây là giả thuyết, không phải kết luận nhân quả. |
| BM25 đúng, CLIP sai | page is showing new bible 's in an reading application | 220 | 5 | 30 | bible, new | Caption trùng từ hiển thị/tên app; CLIP có thể nhầm các bố cục thị giác tương tự. Đây là giả thuyết, không phải kết luận nhân quả. |
| BM25 đúng, CLIP sai | screen showing options in extras | 256 | 1 | 17 | extras, screen | Caption trùng từ hiển thị/tên app; CLIP có thể nhầm các bố cục thị giác tương tự. Đây là giả thuyết, không phải kết luận nhân quả. |

Đúng/sai ở phần (c) được định nghĩa theo top-10. Những nguyên nhân trên là diễn giải dự đoán, không suy ra nhân quả từ metric. Các category giữ nguyên tên trong dữ liệu nguồn; mọi nhãn thuyết minh dùng tiếng Việt.

## Bổ sung Phase 3

### Image → Image cùng ứng dụng

3,864 truy vấn hợp lệ, 808 app có ≥2 màn hình test. Gallery mỗi truy vấn có 4,309 ảnh test, loại chính truy vấn. Liên quan khi cùng app_package.
P@k lấy số ảnh liên quan chia k; AP@10 lấy tổng precision tại hạng liên quan chia min(số ảnh liên quan trong gallery, 10). Baseline ngẫu nhiên là kỳ vọng giải tích của hoán vị không hoàn lại, không có self-match.

| Phương pháp | P@5 | P@10 | mAP@10 |
| --- | --- | --- | --- |
| b32_pad | 0.187371 | 0.117883 | 0.177297 |
| l14_pad | 0.294048 | 0.193142 | 0.299381 |
| random_analytic | 0.001472 | 0.001472 | 0.000748 |

Đây là giao thức ảnh chụp → ảnh chụp cùng app, khác semantic → screenshot. Kết quả semantic âm tính ở phần Phase 2 và results.json được giữ nguyên, không thay thế bằng bảng này.

### Bootstrap ghép cặp theo màn hình

Resample 4,310 màn hình test kèm đủ năm caption/màn hình; 1,000 lần, seed 42, CI percentile 95%. Cùng các mẫu bootstrap cho mọi phương pháp và hiệu. Không chọn lại model/alpha trên test.

| Phương pháp | R@10 [CI 95%] | MRR [CI 95%] |
| --- | --- | --- |
| bm25 | 0.247981 [0.239719, 0.256102] | 0.151840 [0.145923, 0.157889] |
| l14_pad | 0.339072 [0.329557, 0.349513] | 0.198459 [0.191904, 0.205249] |
| rrf | 0.358237 [0.349370, 0.368075] | 0.221811 [0.214834, 0.228878] |
| weighted | 0.384733 [0.375265, 0.395037] | 0.238238 [0.231428, 0.245749] |

| Hiệu ghép cặp | Δ R@10 [CI 95%] | Δ MRR [CI 95%] |
| --- | --- | --- |
| weighted_minus_l14_pad | 0.045661 [0.041205, 0.050302] | 0.039779 [0.036355, 0.043102] |
| weighted_minus_bm25 | 0.136752 [0.129048, 0.144734] | 0.086398 [0.080805, 0.092134] |

- weighted_minus_l14_pad: R@10: CI không chứa 0, cải thiện có ý nghĩa theo giao thức bootstrap này; MRR: CI không chứa 0, cải thiện có ý nghĩa theo giao thức bootstrap này.
- weighted_minus_bm25: R@10: CI không chứa 0, cải thiện có ý nghĩa theo giao thức bootstrap này; MRR: CI không chứa 0, cải thiện có ý nghĩa theo giao thức bootstrap này.

Giới hạn: giả định các màn hình là block độc lập; các màn hình cùng app có thể tương quan. Chưa bootstrap theo app và không hiệu chỉnh kiểm định nhiều so sánh.
Tên cụm 1 được đổi thành **Chào mừng / giới thiệu ứng dụng**; không chạy lại K-means hoặc sửa cluster_id.
Trong JSON Phase 2, khóa hybrid vẫn có nghĩa RRF; từ Phase 3, mode hybrid của ứng dụng là weighted, mode rrf là RRF. Các số liệu Phase 2 không đổi.
