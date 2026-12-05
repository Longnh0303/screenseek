# Báo cáo Phase 5 — Bổ sung theo đề cuối kỳ

Ngày thực hiện: **05/12/2026 (Asia/Bangkok)**. Đã đọc `AGENTS.md` và
`docs/tasks/phase5.md`. Hoàn thành phần chỉnh sửa và kiểm tra trong phạm vi
cho phép; các giới hạn về thời gian chạy và phân trang được nêu ở mục 4.

## 1. Nội dung bảng tác động (copy nguyên văn)

Đã thêm tiểu mục **Ảnh hưởng của giải pháp** ở cuối phần **Xác định bài toán
và yêu cầu giải pháp**, ngay sau **Phạm vi và ràng buộc** trong `ba/main.tex`.
Bảng gồm ba đối tượng × hai phạm vi, dùng `tabularx`, cột `L{1.8cm}`/`X`,
`booktabs` và cỡ chữ nhỏ theo style bảng sẵn có. Dưới đây là nguyên văn bảng:

```latex
\begin{table}[H]
\centering
\caption{Tác động dự kiến của ScreenSeek theo đối tượng và phạm vi.}
\label{tab:solution-impact}
\small
\begin{tabularx}{\linewidth}{@{}L{1.8cm}XX@{}}
\toprule
\textbf{Đối tượng} & \textbf{Cục bộ} & \textbf{Toàn cục} \\
\midrule
Cá nhân & Rút ngắn thời gian tìm tham chiếu UI cho tác vụ thiết kế; người dùng cần kiểm tra kết quả để tránh sao chép máy móc. & Mở rộng khả năng học và tái sử dụng tri thức thiết kế; lạm dụng mẫu có sẵn có thể làm giảm sáng tạo cá nhân. \\
Tổ chức & Hỗ trợ chia sẻ mẫu trong nhóm và giảm chi phí tra cứu; gửi ảnh cho API LLM bên ngoài có thể làm lộ dữ liệu riêng tư hoặc thiết kế nội bộ. & Tích luỹ tri thức thiết kế dùng chung giữa các nhóm; phụ thuộc API LLM bên ngoài gây rủi ro về chi phí, tính sẵn sàng và chính sách dữ liệu. \\
Xã hội & Giúp cộng đồng học tập tiếp cận ví dụ UI; cần ghi nguồn và tôn trọng bản quyền giao diện của bên thứ ba khi tái sử dụng. & Thúc đẩy phổ biến tri thức thiết kế; việc ưu tiên các mẫu phổ biến có thể dẫn tới đồng nhất hoá thiết kế và giảm đa dạng giao diện. \\
\bottomrule
\end{tabularx}
\end{table}
```

Đoạn văn ngay sau bảng nhắc tới `Bảng~\ref{tab:solution-impact}`, phân biệt
các tác động dự kiến với hiệu quả đã được đo; đề cập kiểm tra tính phù hợp,
giấy phép/bản quyền, hạn chế gửi ảnh nhạy cảm, quản lý quyền truy cập/chi phí
và khả năng tìm kiếm cục bộ khi API LLM gián đoạn. Không thêm số liệu thực nghiệm.

## 2. Diff README (tóm tắt các mục mới)

`README.md` được thêm **91 dòng**, không xóa hoặc sửa nội dung cũ. Đã đối
chiếu bằng cách bỏ khối bổ sung và xác nhận nội dung còn lại giống trước.
Năm mục mới:

- **Dữ liệu & giấy phép:** liên kết Hugging Face gốc và đích chuyển hướng,
  revision `fcd10c2` cùng SHA đầy đủ, liên kết CC-BY-4.0 và nghĩa vụ ghi nguồn;
  trích dẫn RICO (Deka và cộng sự, UIST 2017) và Screen2Words (Wang và cộng sự,
  UIST 2021). Thông tin thư mục công trình được đối chiếu tài liệu tham khảo
  sẵn có; không sửa `report/`.
- **Mô hình và thư viện:** đối chiếu YAML cho `ViT-L-14` /
  `laion2b_s32b_b82k`, `ViT-B-32` / `laion2b_s34b_b79k` và `gpt-4o-mini`.
  Đối chiếu `requirements.txt` cho OpenCLIP 3.3.0, OpenAI SDK 3.46.0,
  torch 2.14.1+cu126, torchvision 0.29.1+cu126, FAISS CPU 1.15.1,
  rank-bm25 0.2.2, scikit-learn 1.9.1 và Gradio 6.31.0.
- **Tái lập kết quả chính:** chuỗi lệnh kích hoạt `.venv` → kiểm tra streaming
  → tải/build → embedding/index → `eval/run_eval.py`, dùng `python -X utf8`
  trên Windows; nhắc STOP khi view hierarchy thiếu/rỗng, chọn tham số trên
  val, không dùng caption cho BM25 và vị trí đầu ra. Nêu rõ sự khác nhau giữa
  khóa `hybrid` lịch sử Phase 2 và mode ứng dụng Phase 3. Thời gian encode
  80,65 / 53,79 / 291,61 / 267,44 giây được lấy từ báo cáo Phase 2; tổng phần
  encode khoảng 11 phút 33 giây, chưa gồm tải/nạp model và tạo index. Thời
  gian chạy lại embedding/index với cache hợp lệ là 5,83 giây. Đánh dấu rõ
  các bước chưa có số đo tổng trong báo cáo nguồn, không chạy lại pipeline nặng.
- **Đóng góp thành viên:** giữ đúng placeholder `<!-- planner sẽ cung cấp -->`.
- **Khai báo sử dụng AI:** giữ đúng placeholder `<!-- planner sẽ cung cấp -->`.

## 3. Pytest và kiểm tra bổ sung

Lệnh chạy bằng Python **3.11.15** trong `.venv` do uv tạo:

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:HF_DATASETS_OFFLINE = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
& .\.venv\Scripts\python.exe -B -X utf8 -m pytest -q
```

Kết quả: **104 passed in 26.30s**, mã thoát **0**. Log được lưu tại
`logs/phase5_pytest.log` (gitignore). Không thêm test mới cho thay đổi tài liệu.

Các kiểm tra bổ sung đã đạt:

- Cân bằng ngoặc và môi trường LaTeX trong tiểu mục mới; bốn hàng bảng
  (gồm tiêu đề) đều có đúng hai dấu `&` và kết thúc bằng `\\`; không có
  `%`/`_` chưa escape. Label duy nhất và tham chiếu `\ref` khớp nhau.
- Vị trí tiểu mục đúng yêu cầu; phần BA cũ giữ nguyên sau khi loại khối thêm.
  Không có số liệu mới trong nội dung bảng hoặc đoạn văn.
- Định danh model, pretrained, revision và phiên bản thư viện trong README
  khớp cấu hình/requirements; cả bốn đường dẫn script tái lập đều tồn tại;
  có đúng hai placeholder theo đặc tả.
- `git diff --check` đạt; chỉ có cảnh báo LF sẽ chuyển thành CRLF theo cấu hình Git.
- Đối chiếu SHA-256 trước/sau toàn bộ **67 tệp**, kể cả tệp bị gitignore nếu có,
  trong `report/`, `slides/`, `src/`: danh sách tệp và nội dung giữ nguyên.
  `git diff --name-only -- report/ slides/ src/` rỗng. Đã tắt ghi bytecode
  trong lúc test để không sinh thay đổi vào `src/`.
- Git HEAD giữ nguyên; không commit, không khởi động server, không chạy lại
  tải dữ liệu, embedding, đánh giá nặng hoặc sinh hình. Bằng chứng đối chiếu
  lưu trong `logs/phase5_validation.json` (gitignore).

Các tệp đầu ra của công việc: `ba/main.tex`, `README.md` và báo cáo này.
`docs/tasks/phase5.md` đã là tệp untracked trước khi làm và được giữ nguyên.

## 4. Sai khác so với spec

- **Thời gian tái lập:** các báo cáo `docs/tasks/phase*_report.md` không ghi
  thời gian toàn trình của kiểm tra/tải/build và `eval/run_eval.py`. README
  cung cấp toàn bộ số đo encode/cache có căn cứ và ghi rõ phần thiếu; chưa
  thể đưa ước tính tổng cho các bước này từ đúng nguồn mà spec yêu cầu.
  Không lấy thời gian cache thay cho lần chạy đầu hoặc chạy lại pipeline để đo.
- **Giới hạn kiểm tra LaTeX:** máy không có XeLaTeX, Tectonic hoặc pdfLaTeX,
  đúng bối cảnh đặc tả. Nội dung được giữ ngắn (một bảng và một đoạn văn)
  để đáp ứng giới hạn một trang; đã kiểm tra tĩnh nhưng chưa thể xác nhận
  phân trang thực tế bằng bản biên dịch.
- Không có sai khác khác về phạm vi chỉnh sửa, ngôn ngữ, nội dung bắt buộc,
  placeholder hoặc yêu cầu không commit.
