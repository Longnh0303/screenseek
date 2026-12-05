# ScreenSeek

Tiểu dự án truy hồi ảnh chụp màn hình giao diện di động. Phase 1 thiết lập môi
trường và kiểm tra dataset trước khi chuẩn bị dữ liệu. Phase 2 bổ sung lõi truy
hồi và đánh giá; Phase 3 cung cấp ứng dụng Gradio và trợ lý hội thoại tiếng Việt.

## Chạy ứng dụng Phase 3

Điều kiện: đã có SQLite, ảnh, embedding/index và BM25 của Phase 2. Không cần tải
lại dataset hoặc encode lại. Dùng Python 3.11 trong `.venv` do uv tạo:

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/run_app.py
```

Mở `http://127.0.0.1:7860`. Nhấn Ctrl+C để dừng server sau khi dùng; chỉ thêm
`--share` nếu thực sự muốn mở liên kết công khai. Bốn tab:

- **Tìm bằng văn bản:** mô tả tiếng Anh, Hybrid/RRF/BM25/CLIP, k=5–30, lọc category
  và package/tên app chính xác. Chọn ảnh để xem năm caption, UI text, components,
  tên cụm và hạng/điểm hai nhánh; có nút xem ảnh toàn màn hình.
- **Tìm bằng ảnh:** tải ảnh hoặc chọn một trong ba ảnh test ví dụ; dùng CLIP L-14 pad.
- **Trợ lý:** viết tiếng Việt hoặc đính kèm ảnh; thử tìm đăng nhập Google → hỏi
  "Màn hình thứ 2 có gì?" → "So sánh màn hình 1 và 3". Số thứ tự luôn trỏ vào
  lượt tìm gần nhất, không đổi khi hỏi chi tiết/so sánh. Nút cuộc trò chuyện mới
  xóa lịch sử, danh sách ID và ảnh của riêng phiên đó.
- **Giới thiệu:** mô tả hệ thống và bảng kết quả đọc từ `eval/results/results.json`.

Đặt `OPENAI_API_KEY` trong `.env` (không commit); model `gpt-4o-mini`, temperature
0,2 và giới hạn bốn vòng tool trong config. Hai tab tìm kiếm chạy cục bộ, không
phụ thuộc key/API. Văn bản và ảnh trong tab Trợ lý được gửi đến OpenAI; không
tải dữ liệu nhạy cảm. Log latency/tool/tham số/token ở `logs/` được gitignore,
không lưu key hoặc base64 ảnh. Prompt nằm trong `prompts/system_vi.md`.

### Đánh giá và tái lập bằng chứng

```powershell
python -m pytest -q
python eval/chatbot_eval.py
python scripts/08_latency.py
python -m playwright install chromium
python scripts/09_capture_ui.py
python scripts/10_supplement_evaluation.py
```

- `chatbot_eval.py` gọi API thật cho 20 kịch bản/26 lượt, phát sinh chi phí;
  ghi `eval/results/chatbot_eval.json` và transcript đầy đủ trong `docs/chatbot_eval.md`.
  Giá trong config chỉ là giả định ước tính, không phải số tiền hóa đơn.
- `08_latency.py` warm-up trước khi đo 50 truy vấn mỗi mode trên gallery all;
  ghi mẫu thô vào `eval/results/latency.json` và bảng `docs/latency.md`. Dừng app
  và tác vụ GPU khác trước khi đo để giảm nhiễu.
- `09_capture_ui.py` tự khởi động app, dùng Chromium headless 1440×900, DPR=2,
  chụp bốn PNG ở `report/figures/` và luôn dừng cây tiến trình server khi xong,
  kể cả khi thao tác lỗi. Mặc định yêu cầu cổng trống; tùy chọn
  `--existing-server` không sở hữu server, người chạy phải tự dừng server đó.
- `10_supplement_evaluation.py` làm Bước 0 sau cùng: đọc cache có kiểm tra
  fingerprint/ID, đánh giá cùng app, bootstrap theo block năm caption, đổi tên
  cụm 1. Không encode/chạy K-means lại hoặc thay kết quả semantic âm tính Phase 2.

Các script đều nhận `--config`. Báo cáo nghiệm thu: `docs/tasks/phase3_report.md`.

## Thiết lập môi trường (Windows PowerShell)

```powershell
uv venv --python 3.11
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
python -c "import torch; print(torch.cuda.is_available())"
```

`requirements.txt` ghim torch/torchvision CUDA 12.6 và dependency các phase.
Sao chép `.env.example` thành `.env` để dùng trợ lý; bước kiểm tra dataset không
cần OpenAI API key. Đường dẫn và tham số nằm trong `configs/config.yaml`, tương
đối theo thư mục gốc dự án. Các script nhận `--config` để chọn cấu hình khác.

Trên máy này, uv 0.11.32 báo lỗi liên kết phiên bản phụ của Python dù đã tải
interpreter và thử cài lại. Interpreter do uv tải vẫn hoạt động. Nếu gặp lỗi
`Missing expected target directory for Python minor version link`, chỉ định
trực tiếp interpreter đã có, không cần thay Python hệ thống:

```powershell
uv venv --python (Join-Path (uv python dir) 'cpython-3.11.15-windows-x86_64-none\python.exe')
```

## Kiểm tra dataset

```powershell
python scripts/01_inspect_dataset.py
```

Script stream một số bản ghi mỗi split, ghi `docs/data_inspection.md` và lưu
bằng chứng trong `data/raw/` được gitignore. Mã thoát 2 nghĩa là
`view_hierarchy` thiếu hoặc rỗng: STOP, không tiếp tục tạo parser, dataset,
database hoặc EDA. Xem `docs/tasks/phase1.md` và `docs/tasks/phase1_report.md`.

## Tạo dữ liệu và thống kê

Chỉ thực hiện sau khi bước kiểm tra đạt:

```powershell
python scripts/02_build_dataset.py
python -m pytest -q
```

Revision nguồn được ghim để tái lập. Hugging Face tự chuyển định danh dataset
yêu cầu sang `bevaya/RICO-Screen2Words`; tài liệu kiểm tra ghi rõ việc chuyển
hướng này, không thay bằng dataset khác.

- Cache Hub và Arrow nằm trong `data/raw/`.
- Ảnh chụp được lưu dưới dạng JPEG RGB trong `data/images/`, cạnh dài nhất
  1024 pixel, chất lượng 90, giữ tỷ lệ với sai số làm tròn pixel.
- Ảnh semantic giữ kích thước và kênh màu gốc, lưu dưới dạng PNG không mất dữ
  liệu trong `data/images_semantic/`.
- `data/db/screenseek.db` lưu caption, UI text hiển thị, số lượng component,
  đường dẫn ảnh tương đối và kích thước ảnh chụp đã lưu.
- `docs/data_stats.md` cùng ba PNG 300 dpi trong `report/figures/` tổng hợp mọi
  split. Thống kê dùng cả năm caption và có thêm kết quả của caption đầu tiên.
- Nhãn trục và tiêu đề biểu đồ dùng tiếng Việt với font DejaVu Sans.

Chạy lại sẽ bỏ qua ảnh đã có và upsert bản ghi database. Bộ tạo dữ liệu vẫn
phân tích từng bản ghi và kiểm tra tổng số bản ghi. View hierarchy thiếu/rỗng
cũng làm dừng quá trình này; JSON không rỗng nhưng sai định dạng sinh cảnh báo
và kết quả parser rỗng. Không dùng OCR hay nguồn thay thế. Thay cấu hình ảnh
không làm ảnh đã tồn tại được tạo lại.

## Sinh lại EDA mà không tải dataset

Khi SQLite đã có, chỉ gọi phần thống kê; không chạy lại script kiểm tra hoặc
script tạo dataset. Đoạn lệnh sau không gọi Hugging Face và không đổi dữ liệu:

```powershell
@"
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path("src").resolve()))
from screenseek.config import load_config
from screenseek.stats import write_statistics
config = load_config(Path("configs/config.yaml"))
summary = json.loads(config["paths"]["build_summary"].read_text(encoding="utf-8"))
write_statistics(config, summary)
"@ | python -X utf8 -
```

## Cấu trúc gói

- `config.py`: đọc YAML và cấu hình cache Hugging Face trong dự án.
- `vh_parser.py`: trích xuất node hiển thị bằng đệ quy, ánh xạ class/ancestors.
- `data.py`: chuẩn bị ảnh song song có giới hạn và tạo dataset idempotent.
- `db.py`: schema, index, upsert và các hàm `ScreenDatabase.get_screen`,
  `get_screens`, `iter_split`; dùng database qua context manager.
- `stats.py`: thống kê mô tả và biểu đồ matplotlib không tương tác.

Các module nằm trong `src/screenseek/`. Test gồm ba view hierarchy thực
(mỗi split một mẫu), STOP, JSON sai định dạng, khả năng hiển thị, ánh xạ
component, hàm SQLite, kiểm tra offline toàn trình thu nhỏ và idempotence.
Test ngôn ngữ đối chiếu nhãn biểu đồ và glyph tiếng Việt của DejaVu Sans.
Phase 1 không triển khai embedding, indexing/search, chatbot hoặc UI.
Phase 2 chỉ bổ sung lõi truy hồi bên dưới; chatbot/UI được triển khai ở Phase 3.

## Phase 2 — index, tìm kiếm, đánh giá và phân cụm

Kích hoạt `.venv` Python 3.11 do uv tạo trước khi chạy. Các dependency
`open-clip-torch`, `faiss-cpu`, `rank-bm25`, `scikit-learn` và torch/torchvision
cu126 đã ghim trong `requirements.txt`; không dùng Python hệ thống.

```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONUTF8 = "1"
python scripts/02_build_dataset.py
python scripts/03_embed.py
python eval/run_eval.py
python scripts/06_cluster.py
python -m pytest -q
python scripts/07_report.py
```

- Bước build lấy thêm `category`, `play_store_name` từ parquet đã cache, phân
  loại lại `Layout`, upsert DB và sinh lại EDA; bỏ qua ảnh đã tồn tại. Migration
  tự thêm ba cột, không xóa `cluster_id` khi chạy build lại.
- `03_embed.py` tạo B-32 pad, B-32 crop, semantic B-32 pad và L-14 pad; chạy
  fp16 trên CUDA, lưu float32 chuẩn hóa L2 cùng ID trong `data/emb/`. Padding
  nền trắng giữ toàn bộ đầu/cuối màn hình; crop chỉ là ablation.
- Script embedding cũng tạo FlatIP theo gallery all/val/test trong `data/index/`.
  Chạy lại không encode nếu model, tiền xử lý, ID và thông tin tệp ảnh không đổi.
- Đánh giá dùng **toàn bộ** 21.550 caption test/4.310 ảnh test. Model CLIP tốt
  nhất và alpha weighted được chọn chỉ trên gallery/caption val. BM25 chỉ dùng
  UI text + tên Play Store, không dùng caption hoặc package name.
- JSON và hạng từng truy vấn ở `eval/results/`; bảng ở `docs/eval_results.md`.
  Benchmark HNSW đo độ giao top-10 so với Flat, không nhầm với Recall đúng ảnh.
- Phân cụm dùng K-means trên cả 22.417 vector B-32 pad; chọn K bằng silhouette
  cùng mẫu 5.000, n_init=10, seed 42; ghi DB, `docs/clusters.md` và ba hình.
- `07_report.py` lưu ba demo top-5 và tổng hợp đúng bảy mục vào
  `docs/tasks/phase2_report.md`. Sáu hình Phase 2 nằm ở `report/figures/`,
  nhãn tiếng Việt, DejaVu Sans, 300 dpi.

### Tìm kiếm CLI và API

```powershell
python scripts/search_cli.py "login screen with google button" --mode hybrid -k 5
python scripts/search_cli.py "shopping cart with checkout button" --mode hybrid -k 5
python scripts/search_cli.py "settings page with toggle switches" --mode hybrid -k 5
python scripts/search_cli.py "settings page with toggle switches" --mode weighted -k 5
python scripts/search_cli.py "login" --mode clip --gallery test --category Communication -k 5
```

`SearchEngine(config=None)` nạp metadata một lần và nạp lười model/index theo
gallery; tái sử dụng cùng instance trong Phase 3. `search_text` có mode `bm25`,
`clip`, `hybrid` (weighted từ Phase 3), `rrf` và bí danh `weighted`; `gallery` là
`all` hoặc `test`. Trong JSON kết quả Phase 2, khóa `hybrid` vẫn là RRF, không
đổi số liệu lịch sử. Bộ lọc
`category` khớp chính xác, `app` nhận package hoặc tên Play Store. Bộ lọc lấy
dư top-500 mỗi nhánh rồi lọc, nên có thể trả ít hơn k khi ít ứng viên phù hợp.
`search_image` nhận PIL hoặc đường dẫn và chỉ hỗ trợ mode `clip`: không tự
sinh OCR/caption để ép ảnh vào BM25. Kết quả gồm ID, điểm, hạng, hạng từng
nhánh, điểm từng nhánh, caption đầu tiên, package, category, cluster_id,
cluster_name và đường dẫn ảnh tuyệt đối. Payload gửi cho model không có đường dẫn cục bộ.

Mọi tham số điều chỉnh nằm trong `configs/config.yaml`. Mặc định ứng dụng là
L-14 pad và α=0,6, theo lựa chọn trên val trong
`eval/results/selection.json`. Cache BM25 là pickle **chỉ từ dự án tự tạo**,
không nạp tệp pickle không tin cậy. Dữ liệu, trọng số và index không đưa vào Git.

Kết quả thực nghiệm không đồng nghĩa mọi demo đều hoàn hảo: RRF còn nhầm
định danh `view.toggle...` trong UI text của trang video với trang cài đặt.
Weighted fusion đã chọn trên val giảm nhiễu cho truy vấn này, nhưng vẫn có
false positive. Image→Image từ ảnh semantic dạng bản đồ màu component rất
yếu; xem phân tích và giới hạn trong báo cáo, không dùng thay kết quả đo thật.

## Dữ liệu & giấy phép

Nguồn dữ liệu trên [Hugging Face: rootsautomation/RICO-Screen2Words](https://huggingface.co/datasets/rootsautomation/RICO-Screen2Words)
được máy chủ chuyển hướng sang [bevaya/RICO-Screen2Words](https://huggingface.co/datasets/bevaya/RICO-Screen2Words).
Revision ghim trong `configs/config.yaml` là **`fcd10c2`**, đầy đủ
`fcd10c2cda2538ed71b1028984675fa29854283b`. Bộ dữ liệu công bố giấy phép
[CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/); khi sử dụng cần ghi
nguồn, dẫn giấy phép và nêu các thay đổi. Giấy phép dữ liệu không mặc nhiên
cấp quyền sao chép mọi tài sản giao diện của bên thứ ba.

Trích dẫn hai công trình nguồn:

- Biplab Deka và cộng sự (2017). *Rico: A Mobile App Dataset for Building
  Data-Driven Design Applications*. UIST, tr. 845–854.
- Bryan Wang, Gang Li, Xin Zhou, Zhourong Chen, Tovi Grossman và Yang Li (2021).
  *Screen2Words: Automatic Mobile UI Summarization with Multimodal Learning*.
  UIST, tr. 498–510.

## Mô hình và thư viện

Các định danh mô hình bên dưới được đối chiếu với `configs/config.yaml`;
phiên bản thư viện được lấy từ `requirements.txt`.

| Thành phần | Mô hình hoặc phiên bản |
| --- | --- |
| OpenCLIP | `open-clip-torch==3.3.0` |
| CLIP L-14 | `ViT-L-14`, pretrained `laion2b_s32b_b82k`; pad, mô hình mặc định |
| CLIP B-32 | `ViT-B-32`, pretrained `laion2b_s34b_b79k`; pad/crop và semantic pad |
| Trợ lý OpenAI | `gpt-4o-mini`; SDK `openai==3.46.0` |
| PyTorch | `torch==2.14.1+cu126`, `torchvision==0.29.1+cu126` (wheel CUDA 12.6) |
| FAISS | `faiss-cpu==1.15.1` |
| BM25 | `rank-bm25==0.2.2` |
| scikit-learn | `scikit-learn==1.9.1` |
| Gradio | `gradio==6.31.0` |

`gpt-4o-mini` là tên model API trong cấu hình, không phải phiên bản package
hay một snapshot cố định. Tìm kiếm mặc định dùng L-14 pad và weighted α=0,6,
chọn trên val; BM25 chỉ lập chỉ mục `ui_text` + `play_store_name`, không dùng caption.

## Tái lập kết quả chính

Dùng Python 3.11 trong `.venv` do uv tạo. Trên console Windows, chạy Python
với **`-X utf8`** để đọc/ghi và hiển thị tiếng Việt nhất quán. Từ thư mục gốc,
sau bước thiết lập môi trường ở trên, chạy lần lượt; chỉ tiếp tục sau khi
từng lệnh thành công:

```powershell
.\.venv\Scripts\Activate.ps1
python -X utf8 scripts/01_inspect_dataset.py
# Chỉ chạy các bước sau nếu kiểm tra đạt; mã thoát 2 là STOP.
python -X utf8 scripts/02_build_dataset.py
python -X utf8 scripts/03_embed.py
python -X utf8 eval/run_eval.py
```

Lệnh kiểm tra stream mẫu và ghim revision; lệnh build tải/cache đầy đủ các
split, kiểm tra view hierarchy, chuẩn bị ảnh, SQLite và EDA. Nếu view hierarchy
thiếu/rỗng phải dừng, không dùng OCR, caption hoặc dataset khác để thay thế.
Lệnh embedding tạo bốn bộ vector và các FlatIP; lệnh đánh giá tạo/dùng cache
BM25, chọn model/alpha trên val rồi đánh giá toàn bộ 21.550 caption test.
Kết quả chính nằm trong `eval/results/results.json`, `selection.json` và
`docs/eval_results.md`. Khóa `hybrid` trong kết quả Phase 2 vẫn chỉ RRF;
weighted được lưu riêng, còn `hybrid` của ứng dụng Phase 3 là weighted.

Các mốc thời gian tham khảo trên RTX 3060 12 GB, Python 3.11/CUDA 12.6,
lấy từ [báo cáo Phase 1](docs/tasks/phase1_report.md) và
[báo cáo Phase 2](docs/tasks/phase2_report.md):

| Bước | Thời gian tham khảo và phạm vi số đo |
| --- | --- |
| Kiểm tra và tải/build dữ liệu | Báo cáo Phase 1 không lưu thời gian tổng; phụ thuộc mạng, cache và ổ đĩa, chưa có cơ sở để ước tính |
| Encode B-32 pad / crop | 80,65 / 53,79 giây |
| Encode semantic B-32 pad | 291,61 giây |
| Encode L-14 pad | 267,44 giây |
| Tổng phần encode bốn bộ | Khoảng 11 phút 33 giây, cộng từ bốn số đo trên; chưa gồm tải trọng số, nạp model và tạo index |
| Chạy lại embedding/index với cache hợp lệ | 5,83 giây; không nạp model hoặc encode lại |
| `eval/run_eval.py` | Báo cáo Phase 2 không lưu thời gian toàn lệnh; chưa có cơ sở để ước tính lần chạy mới hoặc lần dùng cache |

Đây là các số đo đã có, không phải cam kết thời gian trên máy khác. Khi đã
có cache hợp lệ, xem hướng dẫn từng phần ở trên để tránh tải/encode lại không
cần thiết; không dùng thời gian cache để ước tính lần chạy đầu. Pipeline build
và eval có sinh hình vào `report/figures/`; chỉ chạy khi muốn tái tạo các đầu ra đó.

## Đóng góp thành viên

| Thành viên | Vai trò | Đóng góp chính |
|---|---|---|
| Nguyễn Hải Long | Trưởng nhóm; tích hợp hệ thống, ứng dụng và tài liệu | Điều phối, kiến trúc và cấu hình; thiết lập môi trường; bộ máy tìm kiếm và kết hợp lai (RRF, có trọng số); đánh giá, chọn α, bootstrap; thiết kế giao diện, ứng dụng Gradio, cấu hình nhà cung cấp LLM GPT-4o-mini; báo cáo, slide, video demo; đóng gói và nghiệm thu. |
| Phạm Đức Long | Dữ liệu và khai phá dữ liệu | Khảo sát bộ dữ liệu, bộ phân tích cây giao diện, xây dựng ảnh và SQLite; EDA và biểu đồ; chỉ mục BM25; phân cụm K-means, silhouette, t-SNE, đặt tên cụm; kiểm thử tích hợp. |
| Đặng Đình Khánh | Biểu diễn thị giác và trợ lý hội thoại | Khảo sát các nghiên cứu liên quan; embedding CLIP (đệm vuông/cắt giữa), chỉ mục FAISS/HNSW, đo độ trễ; logic trợ lý (công cụ function calling, lời nhắc, trạng thái phiên); đánh giá trợ lý 20 kịch bản. |

Mức tham gia theo giai đoạn (● phụ trách chính, ○ tham gia):

| Giai đoạn | Nguyễn Hải Long | Phạm Đức Long | Đặng Đình Khánh |
|---|:-:|:-:|:-:|
| Xác định bài toán, khảo sát | ● | ● | ● |
| Dữ liệu và EDA | ○ | ● | ○ |
| Biểu diễn và chỉ mục (BM25, CLIP, FAISS) | ○ | ● | ● |
| Truy hồi lai, thực nghiệm và đánh giá | ● | ○ | ○ |
| Ứng dụng Gradio và trợ lý LLM | ● | ○ | ● |
| Báo cáo, slide, video, trình bày | ● | ○ | ○ |

Mọi thành viên đều tham gia đủ các giai đoạn và nắm được toàn bộ nội dung nghiên
cứu và kết quả. Nội dung đồng bộ với `report/chapters/09_dong_gop_ai.tex`.

## Khai báo sử dụng AI

| Công cụ | Phạm vi sử dụng |
|---|---|
| Claude (Anthropic) | Gợi ý phương án đề tài và thiết kế thực nghiệm; soạn thảo đặc tả công việc cho từng giai đoạn; soạn bản nháp báo cáo LaTeX và slide. |
| OpenAI Codex | Viết mã nguồn (tiền xử lý, chỉ mục, tìm kiếm, đánh giá, ứng dụng, kiểm thử) theo đặc tả do nhóm duyệt. |
| Claude Code (Anthropic) | Chạy kiểm thử, kiểm tra độc lập kết quả của từng giai đoạn trước khi lưu phiên bản. |
| **Nhóm tự thực hiện và kiểm chứng** | Chọn đề tài và quyết định các lựa chọn thiết kế; duyệt đặc tả và tiêu chí nghiệm thu từng giai đoạn; chạy lại quy trình và đối chiếu mọi số liệu trong báo cáo với tệp kết quả gốc; rà soát, chỉnh sửa nội dung cuối cùng; trình bày và trả lời câu hỏi. |

Mô hình GPT-4o-mini là một thành phần của hệ thống (trợ lý hội thoại), không phải
công cụ hỗ trợ viết. Nội dung đồng bộ với `report/chapters/09_dong_gop_ai.tex`.

## Quy ước ngôn ngữ

Tài liệu, báo cáo, docstring, comment và nhãn biểu đồ dùng tiếng Việt. Giữ tên
biến, hàm, file, commit message và log bằng tiếng Anh; thuật ngữ chuyên môn như
embedding, BM25, view hierarchy, SQLite giữ nguyên. Xem `AGENTS.md` để biết
nguyên văn quy ước áp dụng cho Phase 1 và các phase sau.
