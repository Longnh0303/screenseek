# Thống kê dataset ScreenSeek

- Dataset: `rootsautomation/RICO-Screen2Words` (chuyển hướng đến `bevaya/RICO-Screen2Words`).
- Revision: `fcd10c2cda2538ed71b1028984675fa29854283b`.
- Số bản ghi dataset: **22,417**.
- Số bản ghi SQLite: **22,417**.

## Số bản ghi theo split

| Split | Số bản ghi |
| --- | ---: |
| train | 15,743 |
| val | 2,364 |
| test | 4,310 |

## Thống kê văn bản và ứng dụng

- Số ứng dụng duy nhất (app_package phân biệt): **6,269**.
- Số caption: **112,085** (toàn bộ caption trên mọi split).
- Độ dài caption trung bình: **6.57 từ**.
- Trung vị độ dài caption: **7.00 từ**.
- Độ dài caption đầu tiên trung bình: **6.76 từ**.
- Trung vị độ dài caption đầu tiên: **7.00 từ**.
- Độ dài UI text trung bình: **219.15 ký tự**.
- Trung vị độ dài UI text: **141.00 ký tự**.
- UI text rỗng: **321 / 22,417 (1.43%)**.
- Tổng số component hiển thị: **836,587**.
- Số cảnh báo view hierarchy sai định dạng trong lần tạo dữ liệu này: **0**.

Số từ trong caption được tính bằng cách tách theo khoảng trắng. Độ dài UI text được đo sau
khi strip, loại trùng giữ thứ tự, nối bằng ` | ` và cắt theo giới hạn cấu hình.
Chỉ node có `visible-to-user: true` đóng góp văn bản hoặc số lượng component.
Content-desc có thể là chuỗi hoặc danh sách chuỗi; phần tử null bị bỏ qua.

## 20 loại component phổ biến nhất

14 loại rút gọn được quan sát; hiển thị tối đa theo giới hạn yêu cầu.

| Loại component | Số node hiển thị |
| --- | ---: |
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
| RadioButton | 2,464 |
| Switch/Toggle | 1,872 |
| ProgressBar | 1,360 |
| WebView | 1,117 |

## 15 ứng dụng có nhiều màn hình nhất

| App package | Số màn hình |
| --- | ---: |
| `com.lazada.android` | 45 |
| `com.sleekbit.ovuview` | 37 |
| `com.jet.jet.app` | 33 |
| `com.duolingo` | 32 |
| `com.dw.contacts.free` | 31 |
| `com.moodtools.moodtools` | 31 |
| `com.jcp` | 31 |
| `com.kayak.android` | 29 |
| `com.traveloka.android` | 28 |
| `com.liquable.nemo` | 28 |
| `com.cf.flightsearch` | 26 |
| `com.linkedin.android` | 25 |
| `com.mapmywalk.android2` | 25 |
| `com.enigmapro.wot.knowlege` | 24 |
| `com.trtf.blue` | 23 |

## Biểu đồ

Tệp PNG ở 300 dpi, nhãn tiếng Việt, font DejaVu Sans:

- `report/figures/caption_length_hist.png` (toàn bộ caption).
- `report/figures/component_distribution.png` (số node hiển thị).
- `report/figures/ui_text_length_hist.png` (UI text đã lưu).

## Chuẩn bị ảnh

Ảnh chụp là JPEG RGB, cạnh dài nhất 1024 pixel, chất lượng 90, giữ tỷ lệ với sai số làm tròn pixel.
Width và height trong database mô tả ảnh JPEG đã lưu. Ảnh semantic giữ nguyên
kích thước, kênh màu gốc và được lưu dưới dạng PNG không mất dữ liệu.
