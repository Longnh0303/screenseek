# Báo cáo Phase 1 — cập nhật follow-up 1

Ngày cập nhật: **06/11/2026 (Asia/Bangkok)**. Trạng thái: **HOÀN TẤT**.

Báo cáo theo đúng năm mục của định dạng "Report back" trong đặc tả Phase 1.
Follow-up này áp dụng quy ước ngôn ngữ mới, không tải lại dataset, không
thay đổi logic xử lý dữ liệu hoặc schema SQLite. Phần kiểm tra dataset
dùng lại bằng chứng thực đã lưu; EDA và cả ba biểu đồ được sinh lại từ DB
sẵn có. Toàn bộ nội dung mô tả dùng tiếng Việt; tên định danh, log, thuật
ngữ chuyên môn và dữ liệu nguồn giữ nguyên.

## 1. Danh sách trường tìm thấy; tình trạng view_hierarchy / image_semantic

- Dataset yêu cầu: `rootsautomation/RICO-Screen2Words`.
- Định danh sau chuyển hướng tự động của máy chủ: `bevaya/RICO-Screen2Words`.
- Revision đã ghim: `fcd10c2cda2538ed71b1028984675fa29854283b`.
- Bước kiểm tra Phase 1 ban đầu đã stream ba bản ghi đầu của mỗi split
  train, val, test; cả chín mẫu có view hierarchy không rỗng.
- Không kích hoạt điều kiện STOP và không dùng OCR, hierarchy tự tạo hoặc
  dataset thay thế. Follow-up chỉ sinh lại tài liệu từ `inspection.json`,
  không gọi lại hàm kiểm tra qua mạng hoặc tải dữ liệu.
- Cả ba split có cùng 16 trường. Feature và kiểu Python chi tiết theo từng
  split được ghi trong `docs/data_inspection.md`.

| Trường | Kiểu trong dataset | Kiểu Python quan sát được |
| --- | --- | --- |
| `screenId` | `int64` | `builtins.int` |
| `captions` | `list[string]` | `list[str]` |
| `file_name` | `string` | `builtins.str` |
| `app_package_name` | `string` | `builtins.str` |
| `play_store_name` | `string` | `builtins.str` |
| `category` | `string` | `builtins.str` |
| `average_rating` | `float64` | `builtins.float` |
| `number_of_ratings` | `string` | `builtins.str` |
| `number_of_downloads` | `string` | `builtins.str` |
| `file_name_icon` | `string` | `builtins.str` |
| `file_name_semantic` | `string` | `builtins.str` |
| `semantic_annotations` | `string` | `builtins.str` |
| `view_hierarchy` | `string` | `builtins.str` |
| `image` | `Image` | `PIL.JpegImagePlugin.JpegImageFile` |
| `image_icon` | `Image` | `PIL.PngImagePlugin.PngImageFile` |
| `image_semantic` | `Image` | `PIL.PngImagePlugin.PngImageFile` |

- `view_hierarchy`: **có và không rỗng**, là chuỗi JSON. Các khóa cấp cao
  nhất là `activity_name`, `activity`, `is_keyboard_deployed`, `request_id`.
  Cây giao diện nằm ở `activity.root`.
- Node có các khóa như `class`, `text`, `content-desc`, `visible-to-user`,
  `children`, `bounds`, `ancestors`, `visibility`, `resource-id`; danh sách
  đầy đủ nằm trong tài liệu kiểm tra. `visible-to-user` là boolean;
  `ancestors` và `bounds` là danh sách. `content-desc` thường là danh sách
  chuỗi/null; parser hỗ trợ cả chuỗi đơn lẫn danh sách, bỏ qua null.
- `image_semantic`: **có**, giải mã thành ảnh PNG thực. Lần tạo toàn bộ dữ
  liệu đã lưu ảnh semantic cho đủ 22.417 màn hình.
- Cả chín mẫu kiểm tra có năm caption. Lần kiểm tra toàn bộ Phase 1 trước
  follow-up đã xác nhận năm caption và `caption_main` trên mọi bản ghi.

### Kích thước ảnh trong các mẫu đã kiểm tra

| Split | screenId | Ảnh chụp (rộng × cao) | Ảnh semantic (rộng × cao) |
| --- | ---: | --- | --- |
| train | 2 | 1080 × 1920 | 1440 × 2560 |
| train | 3 | 1080 × 1920 | 1440 × 2560 |
| train | 4 | 1080 × 1920 | 1440 × 2560 |
| val | 21 | 540 × 960 | 1440 × 2560 |
| val | 23 | 540 × 960 | 1440 × 2560 |
| val | 32 | 1080 × 1920 | 1440 × 2560 |
| test | 118 | 1080 × 1920 | 1440 × 2560 |
| test | 126 | 1080 × 1920 | 1440 × 2560 |
| test | 133 | 1080 × 1920 | 1440 × 2560 |

## 2. Số bản ghi từng split và tổng số bản ghi DB

| Split | Số bản ghi metadata nguồn | Số bản ghi SQLite hiện có |
| --- | ---: | ---: |
| train | 15,743 | 15,743 |
| val | 2,364 | 2,364 |
| test | 4,310 | 4,310 |
| **Tổng** | **22,417** | **22,417** |

- Database: `data/db/screenseek.db`, bảng `screens`; index trên `split` và
  `app_package` giữ nguyên. `PRAGMA integrity_check` sau follow-up trả `ok`.
- Phase 1 trước follow-up đã chạy thành công script tạo dữ liệu hai lần:
  lần đầu lưu 22.417 JPEG và 22.417 PNG semantic; lần sau không tạo ảnh mới,
  bỏ qua đủ 44.834 ảnh và upsert mà không tăng số bản ghi.
- Follow-up không chạy lại bộ tạo dataset thực. Các test toàn trình dùng
  dữ liệu offline thu nhỏ và database tạm, không ghi vào DB của dự án.
- Đối chiếu SHA-256 trước/sau xác nhận tệp DB không đổi một byte:

  `a3b07974c6f3d7924a60e83d6c5a41ab931f6ceb5d5664321b28651e1f5a5a70`

- Kích thước và thời điểm sửa đổi của toàn bộ 44.864 tệp cache/ảnh vẫn
  giống trước follow-up, gồm 44.834 ảnh và 30 tệp cache nguồn. Ba fixture
  view hierarchy thực cũng giữ nguyên SHA-256.

## 3. Nội dung docs/data_stats.md

Dưới đây là toàn bộ nội dung được sinh lại bằng tiếng Việt. Chuỗi số liệu
đã được đối chiếu với bản trước follow-up và không thay đổi:

```markdown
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

13 loại rút gọn được quan sát; hiển thị tối đa theo giới hạn yêu cầu.

| Loại component | Số node hiển thị |
| --- | ---: |
| Other | 496,516 |
| TextView | 179,777 |
| ImageView | 88,578 |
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
```

## 4. Hai bản ghi mẫu từ DB

Các bản ghi được truy vấn từ SQLite ở chế độ chỉ đọc. `ui_text` bên dưới
chỉ lấy tối đa 300 ký tự đầu; `components` được giữ đầy đủ. Caption và
UI text là dữ liệu nguồn nên giữ nguyên tiếng Anh, không dịch hoặc ghi
ngược vào DB.

```json
{
  "screen_id": 2,
  "split": "train",
  "caption_main": "notification displaying a calendar with done option",
  "ui_text": "1990 | Fri, Jun 15 | Previous month | Next month | Done",
  "components": {
    "Other": 14,
    "TextView": 2,
    "ImageButton": 2,
    "Button": 1
  }
}
```

```json
{
  "screen_id": 23,
  "split": "val",
  "caption_main": "pop up box showing browser tips",
  "ui_text": "Browser Tips | 1. Long-press back button to exit browser\n\n2. Swipe from left edge toward the right (---->) to go back\n\n3. Swipe from right edge toward the left (<----)to go forward\n\n4. Visit settings and advanced settings to change options\n\n5. Long-press on the new tab button to open the last closed",
  "components": {
    "Other": 11,
    "TextView": 2,
    "Button": 1
  }
}
```

## 5. Lỗi, cảnh báo, khác biệt với đặc tả và kết quả nghiệm thu

### Thay đổi trong follow-up 1

- Viết lại toàn bộ `AGENTS.md` bằng tiếng Việt, giữ phần kiến trúc, cấu trúc
  thư mục, quy ước và lịch sử Phase 1; chép nguyên văn phần quy ước ngôn ngữ
  từ đặc tả vào mục "Quy ước" và thêm dòng ghi nhận follow-up trong Phase log.
- Chuyển README, tài liệu kiểm tra, tài liệu EDA và báo cáo này sang tiếng
  Việt; chuyển cả hướng dẫn fixture. Không sửa đặc tả đầu vào.
- Chuyển mọi docstring trong `src/`, `scripts/`, `tests/` sang tiếng Việt.
  Không có comment cần dịch. Giữ tên biến/hàm/file và message logging bằng
  tiếng Anh; kiểm tra AST xác nhận các lời gọi logging không thay đổi.
- Cập nhật mẫu sinh tài liệu, không chỉ dịch tệp Markdown một lần, để các
  lần sinh sau vẫn dùng tiếng Việt. Giá trị JSON và nội dung nguồn giữ nguyên.
- Thêm `figures.font_family: DejaVu Sans` trong cấu hình; đặt font cho cả
  ba biểu đồ. Tiêu đề và tên trục dùng tiếng Việt; tên class/component
  Android như TextView, ImageButton, Other giữ nguyên theo taxonomy kỹ thuật.
- Không đổi logic parser, chuẩn bị ảnh, cache, upsert, hàm tra cứu hoặc
  schema SQLite. AST của các module dữ liệu giống bản trước sau khi bỏ
  docstring; AST phép tính thống kê giống bản trước khi chuẩn hóa chuỗi
  hiển thị và bỏ riêng lệnh cấu hình font.

### Chạy lại pytest và EDA/biểu đồ

- Lệnh `.venv/Scripts/python.exe -X utf8 -m pytest -q`: **52 passed**.
  Bộ test giữ ba mẫu hierarchy thực, kiểm tra JSON lỗi, visibility,
  deduplication, truncation, ánh xạ component, STOP, SQLite và idempotence.
  Bổ sung kiểm tra nhãn thực trên cả ba biểu đồ và glyph tiếng Việt của font.
- Lệnh `.venv/Scripts/python.exe -m compileall -q src scripts tests`: đạt.
- Gọi `write_findings` với `data/raw/inspection.json` đã có và gọi
  `write_statistics` với SQLite + `build_summary.json` đã có; không gọi
  `inspect` hoặc `build_dataset` trên dữ liệu thực. SHA-256 của bằng chứng
  kiểm tra không đổi sau khi sinh tài liệu.
- Pytest chạy với `HF_HUB_OFFLINE=1` và `HF_DATASETS_OFFLINE=1`. Trong lần
  sinh tài liệu/EDA, kết nối mạng còn bị chặn bằng kiểm tra runtime.
  Không tải lại dataset, không cài lại dependency.
- Đã sinh lại `caption_length_hist.png`, `component_distribution.png`,
  `ui_text_length_hist.png`: mỗi tệp **3000 × 1800 pixel, 300 dpi**.
  PNG lưu giá trị 299.9994 dpi do làm tròn đơn vị pixel/mét, tương đương
  thiết lập 300 dpi trong cấu hình.
- Đã mở và kiểm tra trực quan cả ba ảnh: dấu tiếng Việt đúng, không có
  ký tự lỗi/ô vuông, tiêu đề và nhãn không bị cắt. Đã đối chiếu glyph của
  từng đoạn chữ với tệp DejaVuSans.ttf thực tế; không thiếu glyph.
- Lần sinh EDA cuối không phát sinh cảnh báo, kể cả cảnh báo font/glyph.
- Số liệu EDA không đổi: 6.269 ứng dụng; 112.085 caption; caption trung bình
  6,57 từ; UI text trung bình 219,15 ký tự; 321 màn hình có UI text rỗng
  (1,43%). UI text rỗng không đồng nghĩa view hierarchy rỗng.

### Lỗi và cảnh báo đã xử lý hoặc lưu từ Phase 1

- Khi bổ sung test kiểm tra nhãn, lần chạy đầu gặp lỗi do monkeypatch
  `Figure.savefig` trước khi matplotlib khởi tạo pyplot. Đã sửa thứ tự
  khởi tạo trong test, không đổi code xử lý dữ liệu; lần chạy cuối đạt
  đủ 52 test. Không còn lỗi hoặc cảnh báo trong bước EDA cuối.
- Lịch sử Phase 1: `uv venv --python 3.11` gặp lỗi liên kết phiên bản phụ
  của uv 0.11.32; tạo `.venv` thành công bằng đường dẫn interpreter
  `cpython-3.11.15-windows-x86_64-none/python.exe` do uv đã tải. README
  ghi rõ cách chỉ định interpreter; follow-up không tải hoặc tạo lại môi trường.
- Lịch sử Phase 1: Hugging Face cảnh báo thiếu HF_TOKEN, cache Windows
  không hỗ trợ symlink và một lần streaming mất kết nối tạm thời rồi tự
  retry. Hai lần kiểm tra và hai lần tạo dataset đều kết thúc mã 0.
  Follow-up không thực hiện lại các yêu cầu mạng này.
- Môi trường đã được xác nhận ở Phase 1: Python 3.11.15, torch
  2.14.1+cu126, torchvision 0.29.1+cu126, CUDA 12.6, RTX 3060;
  `torch.cuda.is_available() == True` và phép tính tensor CUDA thành công.
  `requirements.txt` vẫn ghim 99 package; không thay dependency.

### Phạm vi và bằng chứng

- Tuân thủ quy ước ngôn ngữ mới; chỉ dẫn nhãn tiếng Anh cũ đã được thay thế.
- Không bỏ qua điều kiện STOP; không thêm embedding, FAISS/BM25 search,
  chatbot hoặc UI. Không tạo commit trong follow-up này.
- Các diễn giải từ Phase 1 giữ nguyên: ảnh semantic lưu PNG không mất dữ
  liệu ở kích thước gốc; mục 20 loại component liệt kê toàn bộ 13 loại
  hiện có, không tạo thêm loại giả. `stats.py` là phần tách riêng EDA.
- Bằng chứng follow-up nằm trong `data/raw/` được gitignore:
  `followup1_baseline.json`, `followup1_pytest.log`,
  `followup1_render_validation.json`, `followup1_integrity_validation.json`.
- Bằng chứng gốc vẫn còn: `inspection.json`, `inspection_run.log`,
  `build_first.log`, `build_second.log`, `build_first_summary.json`,
  `build_summary.json`, `image_manifest_first.json`, `validation.json`.
