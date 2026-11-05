# Báo cáo nghiệm thu Phase 3 — ScreenSeek

Ngày thực hiện: **06/11/2026, Asia/Bangkok**. Thứ tự thực hiện: Bước 1–3 →
Bước 4–5 → Bước 0. Không tải lại dataset, không encode lại toàn bộ embedding,
không chạy lại K-means, không commit.

Môi trường xác nhận: Python **3.11.15** trong `.venv` do uv tạo; torch CUDA
**12.6**, NVIDIA GeForce RTX 3060; Gradio **6.31.0**, OpenAI SDK **3.46.0**.

## 1. Latency p50/p95 trên 22.417 màn hình

Gallery `all`; CLIP **L-14 pad**; Hybrid = weighted **α=0,6**; `k=12`.
Mỗi mode có **50 truy vấn test khác nhau**, lấy mẫu không hoàn lại, seed 42.
Model, BM25 và FlatIP được warm-up trước khi đo; chạy tuần tự và đồng bộ CUDA.

| Loại truy vấn | Mode | p50 (ms) | p95 (ms) |
| --- | --- | ---: | ---: |
| Văn bản | Hybrid / weighted | 12,76 | 19,39 |
| Văn bản | RRF | 12,45 | 19,19 |
| Văn bản | BM25 | 0,80 | 1,46 |
| Văn bản | CLIP | 11,22 | 18,92 |
| Ảnh | CLIP | 36,31 | 38,71 |

Text gồm encode, truy hồi, fusion và metadata; image gồm mở/giải mã ảnh,
tiền xử lý, encode và truy hồi. Không gồm HTTP, render Gradio hoặc OpenAI.
Đây là phép đo warm đơn người dùng, không phải benchmark tải đồng thời.
Không dùng các con số này thay latency hội thoại có mạng/API.

Bằng chứng: `docs/latency.md`, `eval/results/latency.json`; thời điểm đo
`2026-11-06T03:31:44.971787+07:00`.

## 2. Kết quả chatbot_eval

Chạy **API thật**, model `gpt-4o-mini`, temperature **0,2**. Có **20 kịch bản /
26 lượt**: tiếng Việt 6; tiếng Anh 3; lọc category 2; hỏi tiếp theo thứ tự 3;
so sánh 2; tìm bằng ảnh test đính kèm 2; ngoài phạm vi 2. Mỗi kịch bản có phiên
mới; các lượt trong cùng kịch bản giữ lịch sử, ảnh và `last_results`.

| Chỉ số | Kết quả |
| --- | ---: |
| Chọn đúng tập tool theo lượt | **26/26 — 100%** |
| Toàn kịch bản chọn đúng tool | **20/20 — 100%** |
| Tham số hợp lệ trên lượt gọi tool | **24/24 — 100%** |
| Tham số hợp lệ trên mọi lượt, kể cả hai lượt không gọi tool | **26/26 — 100%** |
| Bám sát tên class component, lượt chi tiết/so sánh | **6/6 — 100%** |
| Hiểu đúng thứ tự kết quả | **6/6 — 100%** |
| Citation có ID hợp lệ | **26/26 — 100%**, gồm quy ước rỗng ngoài phạm vi |
| Latency mỗi lượt p50 / p95 | **4.429,43 / 5.963,63 ms** |
| Token trung bình mỗi lượt | **4.649,35** |
| Tổng token | **120.883** |
| Chi phí ước tính lượt đánh giá cuối | **0,0206682 USD** |
| Lỗi API trong lượt đánh giá cuối | **0** |

Chi phí tính từ tổng input/output token của mọi request trong lượt, theo giả
định cấu hình **0,15 / 0,60 USD cho một triệu input/output token**; không phải
hóa đơn, không tính ưu đãi cache, thuế hoặc các lần QA/đánh giá trước đó.
Latency gồm API, mạng và tool, không gồm warm-up.

Kiểm tra bám sát tự động chỉ đối chiếu **tên class** được nhắc với hợp components
do tool chi tiết/so sánh trả về. Nó không chứng minh toàn bộ câu trả lời đúng:
chưa tự chấm mọi diễn đạt tiếng Việt, số lượng component hoặc sự quy thuộc từng
component cho từng ảnh trong câu so sánh. Bộ mẫu nhỏ; tỷ lệ 100% không phải bảo
đảm chất lượng tổng quát. Payload tìm kiếm cũng cung cấp components thật để
hạn chế model suy đoán từ UI text; caption không được đưa vào BM25.

Bằng chứng: `eval/chatbot_cases.yaml`, `eval/results/chatbot_eval.json`,
`docs/chatbot_eval.md` có **transcript đầy đủ 20 kịch bản**, tool, tham số, kết
quả kiểm tra, latency, token và chi phí từng lượt. JSON lưu SHA-256 prompt
để đối chiếu với phiên bản đã đánh giá.

## 3. Hai transcript tiêu biểu và nhận xét

### 3.1. Tốt — tìm rồi hỏi đúng màn hình thứ hai

Nguồn: kịch bản `follow_second`, lượt đánh giá cuối.

**Người dùng:** Tìm 5 màn hình đăng nhập

**Tool:** `search_screens(query="login screen", k=5, mode="hybrid",
category=null, app=null)`.

**Trợ lý:**

> 1. [#70856] — Ứng viên màn hình đăng nhập của ứng dụng Maverik Rewards, có TextView (9), EditText (2), ImageView (2).
> 2. [#52213] — Ứng viên màn hình đăng nhập của ứng dụng Axis Mobile, có ImageView (1), TextView (1).
> 3. [#5498] — Ứng viên màn hình đăng nhập của ứng dụng Mobile Patrol, có ImageView (1), Button (3), TextView (1).
> 4. [#66509] — Ứng viên màn hình đăng nhập của ứng dụng Second Phone Text Inv, có TextView (3), EditText (1), Button (2), ImageView (1).
> 5. [#49875] — Ứng viên màn hình đăng nhập của ứng dụng Partyline, có ImageView (2), Button (2), TextView (1).
>
> Kết luận: Các ứng viên màn hình đăng nhập đa dạng về chức năng và thiết kế, phục vụ cho nhiều loại ứng dụng khác nhau.

**Người dùng:** Màn hình thứ 2 có những thành phần gì?

**Tool:** `get_screen_detail(screen_id=52213)`.

**Trợ lý:**

> Màn hình thứ 2 [#52213] có các thành phần sau: ImageView (1), TextView (1). Tổng số node hiển thị là 14. Màn hình này thuộc ứng dụng Axis Mobile trong danh mục Tài chính.

**Nhận xét:** ID 52213 đúng bằng `last_results[1]`, không nhầm thành ID 2.
Components khớp dữ liệu gốc; 14 là số node hiển thị gồm Layout/Other, không
phải tổng hai loại component đã lọc. Kết quả là ứng viên truy hồi, chưa chứng
minh từng màn hình đáp ứng hoàn toàn ý định đăng nhập. Model vẫn có thể dài
hơn chỉ dẫn định dạng ngắn trong prompt.

### 3.2. Lỗi — ảnh markdown cục bộ và thiếu citation, đã sửa sau QA

Nguồn: **lần đánh giá/kiểm tra UI đầu**, không phải kết quả đánh giá cuối.
Bản đầy đủ được giữ trong `eval/results/chatbot_qa_failure.json`. Trích đoạn
dưới đây rút gọn đường dẫn máy thành `<thư mục dự án>`.

**Người dùng:** Tìm cho tôi vài màn hình đăng nhập bằng Google

**Tool:** `search_screens` với truy vấn tiếng Anh mô tả đăng nhập Google.

**Trợ lý, trích đoạn lỗi:**

```text
Dưới đây là một số màn hình đăng nhập có nút đăng nhập bằng Google:
1. **Màn hình 1**: Trang hiển thị thông tin đăng nhập với ứng dụng mạng xã hội.
   - **App**: com.target.socsav
   - **Danh mục**: Shopping
   - ![Màn hình 1](<thư mục dự án>\data\images\33302.jpg)
```

**Nhận xét:** Tập tool và tham số đúng nhưng câu trả lời thiếu `[#33302]`;
đường dẫn Windows không phải URL ảnh dùng được trong trình duyệt, gây ảnh hỏng.
Lần đánh giá đầu có 21 lượt có screens nhưng thiếu citation, cho thấy chỉ
đo chọn tool/bám sát tên component chưa đủ để nghiệm thu UI.

**Cách sửa:** bỏ `image_path` khỏi payload cho model, giữ gallery do ứng dụng
render; prompt cấm markdown ảnh và yêu cầu citation; hậu xử lý gỡ markdown
ảnh tự sinh và bổ sung ID thật nếu thiếu. Thêm test hồi quy và metric citation;
chạy lại đánh giá thật. Không sửa/tô đẹp transcript lỗi cũ. Kiểm tra lỗi API,
thiếu key và thiếu ảnh còn được thực hiện bằng client giả lập trong pytest.

## 4. Image → Image cùng ứng dụng

Truy vấn: mọi ảnh test thuộc app có ít nhất hai màn hình test. Có **3.864 truy
vấn hợp lệ thuộc 808 app**. Gallery mỗi truy vấn: **4.309 ảnh test**, đã loại
chính ảnh truy vấn; liên quan khi cùng `app_package`.

| Phương pháp | P@5 | P@10 | mAP@10 |
| --- | ---: | ---: | ---: |
| CLIP B-32 pad | 0,187371 | 0,117883 | 0,177297 |
| CLIP L-14 pad | **0,294048** | **0,193142** | **0,299381** |
| Ngẫu nhiên, kỳ vọng giải tích | 0,001472 | 0,001472 | 0,000748 |

AP@10 chia cho `min(số màn hình liên quan trong gallery, 10)`. Baseline tính
giải tích cho hoán vị không hoàn lại, không có self-match; có unit test đối
chiếu kỳ vọng AP bằng liệt kê mọi vị trí của hai ảnh liên quan trong 10 hạng.
Cache được kiểm tra fingerprint và thứ tự ID trước khi đọc.

L-14 cao hơn B-32 ở cả ba metric. Đây là **ảnh chụp → ảnh chụp cùng app**,
không phải semantic → screenshot; không dùng kết quả này để thay thế kết quả
semantic âm tính Phase 2, vốn vẫn được giữ nguyên.

Bằng chứng: `eval/results/same_app_retrieval.json`, phần bổ sung
`docs/eval_results.md`.

## 5. Bootstrap CI và ý nghĩa của hiệu Weighted − L-14

Bootstrap **4.310 màn hình**, mỗi block giữ đủ **năm caption**; **1.000 lần**,
seed **42**, percentile CI **95%**. Cùng mẫu resample cho mọi phương pháp,
vì vậy CI của hiệu được tính ghép cặp. Không chọn lại model/α trên test.

| Phương pháp | R@10 [CI 95%] | MRR [CI 95%] |
| --- | --- | --- |
| BM25 | 0,247981 [0,239719; 0,256102] | 0,151840 [0,145923; 0,157889] |
| L-14 pad | 0,339072 [0,329557; 0,349513] | 0,198459 [0,191904; 0,205249] |
| RRF | 0,358237 [0,349370; 0,368075] | 0,221811 [0,214834; 0,228878] |
| Weighted | 0,384733 [0,375265; 0,395037] | 0,238238 [0,231428; 0,245749] |

| Hiệu ghép cặp | Δ R@10 [CI 95%] | Δ MRR [CI 95%] |
| --- | --- | --- |
| Weighted − L-14 | **0,045661 [0,041205; 0,050302]** | **0,039779 [0,036355; 0,043102]** |
| Weighted − BM25 | 0,136752 [0,129048; 0,144734] | 0,086398 [0,080805; 0,092134] |

**Kết luận:** CI của Weighted − L-14 nằm hoàn toàn trên 0 cho cả R@10 và MRR;
cải thiện có ý nghĩa theo giao thức bootstrap này. R@10 tăng khoảng **4,57
điểm phần trăm**, CI khoảng **[4,12; 5,03] điểm phần trăm**. Weighted − BM25
cũng có CI dương ở cả hai metric.

Giới hạn: các màn hình cùng app có thể tương quan; bootstrap theo màn hình
không thay thế bootstrap theo app. Chưa hiệu chỉnh nhiều so sánh. Kết luận
chỉ áp dụng bộ test/giao thức đã nêu, không phải bảo đảm trên mọi dữ liệu mới.

Bằng chứng: `eval/results/bootstrap_ci.json`, SHA-256 nguồn ranks được lưu
trong JSON, `docs/eval_results.md`. Tên cụm 1 đã đổi thành **Chào mừng / giới
thiệu ứng dụng** trong `docs/clusters.md`, `eval/results/clusters.json` và
quy tắc đặt tên; không thay cluster_id hoặc kết quả K-means.

## 6. Ảnh chụp giao diện

Playwright **1.58.0**, Chromium headless **145.0.7632.6**; viewport **1440×900**,
`deviceScaleFactor=2`; mỗi PNG có kích thước thực **2880×1800**. Đã xem ảnh để
kiểm tra nội dung, bố cục và dấu tiếng Việt.

| Tệp | Nội dung |
| --- | --- |
| `report/figures/ui_text_search.png` | Truy vấn `login screen with google button`, gallery và panel chi tiết đã chọn ảnh |
| `report/figures/ui_image_search.png` | Tải ảnh test #118, tìm bằng L-14 pad, gallery và chi tiết |
| `report/figures/ui_chatbot.png` | Hội thoại tiếng Việt tìm kiếm → hỏi màn hình thứ hai, có gallery; tiếp tục so sánh 1 và 3 trong cùng phiên khi kiểm thử |
| `report/figures/ui_about.png` | Giới thiệu và bảng kết quả chính đọc từ artifact Phase 2 |

`eval/results/ui_validation.json` lưu transcript ba lượt của demo, phiên bản
browser, viewport, bốn ảnh, luồng reset phiên và tìm bằng ảnh đính kèm trong
tab Trợ lý, **0 lỗi JavaScript** và **0
HTTP response lỗi** trong lượt chụp. Kiểm tra bổ sung bằng Chrome DevTools:
tìm văn bản, RRF, BM25 với lọc app, mở chi tiết, tìm bằng ảnh ví dụ, hội thoại
và tab giới thiệu; console không có lỗi/cảnh báo ở lượt kiểm tra sau sửa,
các request queue/join và queue/data đều HTTP 200.

## 7. Kiểm thử, lỗi/cảnh báo và sai khác so với spec

- **Pytest: 93 passed**; có test fake client cho dispatch, schema chặt, k sai,
  category sai, ID ngoài last_results, thứ hai → ID thật, so sánh, thiếu ảnh,
  ảnh base64/detail low, lỗi API/thiếu key, JSON sai, giới hạn bốn vòng tool,
  citation, cô lập phiên, hạng gallery, singleton/warm-up và xây đủ bốn tab.
  Có test tính tay cho fusion và metric/bootstrap/baseline bổ sung.
- `uv pip check`: **102 package**, không có dependency lỗi. `git diff --check`
  không có lỗi whitespace; Git chỉ cảnh báo chính sách chuyển LF/CRLF của máy.
- Đã sửa lỗi API Gradio cũ (`show_download_button`) bằng `buttons` tương thích
  bản cài. **Gradio 6.31.0 chỉ hỗ trợ Chatbot messages**, không còn tham số
  `type="messages"`; app dùng định dạng messages trực tiếp, không truyền tham
  số đã bị bỏ. Đây là điều chỉnh tương thích, không đổi mô hình hội thoại.
- Playwright ban đầu timeout khi chờ `networkidle`; đã đổi sang
  `domcontentloaded` và chờ điều khiển/kết quả cụ thể. Script dừng server cả
  khi lỗi; lần chụp cuối thành công, không có bước nào bị chặn.
- Hugging Face cảnh báo chưa có HF_TOKEN và thử URL safetensors nhận 404 trước
  khi dùng trọng số `.bin` đã cache. Không cần key Hugging Face hoặc encode lại.
- `hybrid` của app/CLI từ Phase 3 là weighted; `rrf` là mode riêng. Khóa
  `hybrid` trong JSON Phase 2 vẫn là RRF. `eval/results/results.json` và
  `selection.json` không đổi; Git blob của results.json vẫn là
  `44fa9251fb448ba56cde265bf0a994fa07bc71b7`. Kết quả semantic âm tính được giữ lại.
- Bộ lọc vẫn lấy dư top-500 rồi lọc theo thiết kế Phase 2: có thể trả ít hơn k.
  Không bổ sung OCR, không tạo view hierarchy, không thay dataset. Caption chỉ
  được hiển thị/diễn giải/đánh giá, không đưa vào lexical index.
- `README.md` có cách chạy app, đánh giá, đo latency, chụp ảnh và Bước 0;
  `AGENTS.md` có kiến trúc và Phase log mới. Giữ nguyên các thay đổi có sẵn của
  người dùng trong `.gitignore`, `docs/tasks/phase2_verification.md` và spec Phase 3.
- `.env` và `logs/` được gitignore. Không commit hoặc tạo branch. Các server
  tạo để kiểm thử/chụp ảnh được dừng sau khi xong; kiểm tra lại cổng **7860
  không còn listener** trước khi bàn giao.
