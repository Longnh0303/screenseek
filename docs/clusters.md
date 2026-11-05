# Phân cụm màn hình Phase 2

K-means chạy trên toàn bộ **22,417** embedding CLIP B-32 pad chuẩn hóa L2, n_init=10, seed=42. K được chọn: **10**, silhouette Euclidean **0.012391**, đo trên cùng mẫu 5,000 màn hình cho mọi K.

| K | Silhouette |
| --- | --- |
| 6 | 0.006600 |
| 8 | 0.007457 |
| 10 | 0.012391 |
| 12 | 0.012030 |
| 15 | 0.007016 |
| 20 | 0.004276 |

## Mô tả cụm

Từ khóa là trung bình TF-IDF các caption trong cụm, bỏ stopword tiếng Anh. Caption chỉ dùng diễn giải cụm, không đưa vào BM25. Component đếm theo số node hiển thị; category đếm theo màn hình. Tên tiếng Việt là gợi ý diễn giải từ từ khóa, không phải nhãn ground truth.

| ID | Tên gợi ý | Màn hình | 10 từ khóa | 3 component | 3 category | 6 ID gần tâm |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | Cài đặt và danh sách | 3096 | settings, options, page, list, displaying, pop, app, different, showing, various | Layout: 63964, TextView: 32619, ImageView: 8311 | Communication: 355, Music & Audio: 212, Entertainment: 206 | 46543, 22812, 47933, 54126, 23069, 25568 |
| 1 | Chào mừng / giới thiệu ứng dụng | 1810 | page, welcome, sign, login, app, application, displaying, social, log, screen | Layout: 24061, TextView: 7649, ImageView: 4827 | Social: 153, Communication: 140, Travel & Local: 139 | 2610, 305, 40881, 9915, 69734, 529 |
| 2 | Menu và tùy chọn | 3418 | page, displaying, options, app, list, showing, pop, screen, different, display | Layout: 90289, TextView: 47753, ImageView: 17153 | Travel & Local: 381, Health & Fitness: 357, Education: 291 | 48667, 4849, 26780, 4845, 63225, 41845 |
| 3 | Hình ảnh và thư viện | 2437 | page, displaying, image, app, images, pop, options, showing, different, display | Layout: 48868, ImageView: 17097, TextView: 14318 | Entertainment: 369, Social: 307, Lifestyle: 193 | 19635, 24778, 4735, 3433, 34108, 19992 |
| 4 | Đăng nhập và mạng xã hội | 3741 | page, sign, app, login, displaying, pop, social, account, application, welcome | Layout: 55093, TextView: 18169, ImageView: 8304 | Communication: 452, Social: 423, Shopping: 273 | 40877, 18829, 29589, 60820, 52357, 23943 |
| 5 | Tìm kiếm và màn hình trống | 2691 | page, displaying, app, options, display, screen, showing, blank, search, application | Layout: 38722, TextView: 11650, ImageView: 5571 | Communication: 268, Social: 205, Lifestyle: 200 | 14218, 53049, 18023, 37881, 70192, 37277 |
| 6 | Tin tức và thể thao | 1514 | news, page, displaying, app, list, sports, showing, articles, videos, screen | Layout: 44755, TextView: 18162, ImageView: 11732 | Sports: 298, News & Magazines: 277, Entertainment: 219 | 1040, 39710, 42626, 10228, 1042, 26569 |
| 7 | Bản đồ và thời tiết | 551 | map, location, page, locations, displaying, weather, app, navigation, search, view | Layout: 12571, TextView: 3233, ImageView: 2606 | Maps & Navigation: 113, Weather: 101, Travel & Local: 85 | 28947, 881, 3086, 7426, 8264, 7084 |
| 8 | Hộp thoại thông tin | 1778 | page, pop, displaying, information, app, showing, application, options, display, screen | Layout: 26155, TextView: 10781, ImageView: 3579 | Books & Reference: 191, Health & Fitness: 133, Education: 132 | 50600, 786, 50593, 4450, 3013, 48613 |
| 9 | Mua sắm và ẩm thực | 1381 | shopping, page, app, displaying, food, products, application, showing, display, screen | Layout: 38720, TextView: 15443, ImageView: 9398 | Shopping: 619, Lifestyle: 153, Food & Drink: 136 | 8598, 14712, 15681, 66545, 32318, 18090 |

## Hình minh họa

- `report/figures/silhouette_vs_k.png`: đường chọn K.
- `report/figures/tsne_clusters.png`: cùng mẫu 5.000, PCA 50 chiều trước t-SNE; vị trí không biểu diễn khoảng cách toàn cục chính xác.
- `report/figures/cluster_montage.png`: mỗi hàng một cụm, sáu ảnh có khoảng cách Euclidean đến tâm nhỏ nhất.

`screens.cluster_id` đã được cập nhật; chạy build lại không xóa nhãn cụm. Cache K-means và t-SNE được kiểm tra theo embedding/cấu hình/seed.
