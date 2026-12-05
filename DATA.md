# Dữ liệu — ScreenSeek

Dự án dùng bộ dữ liệu công khai **RICO-Screen2Words**. Bộ dữ liệu không được đính kèm trong bài nộp vì dung lượng lớn: bản thô khoảng 9,3 GB, toàn bộ dữ liệu dẫn xuất khoảng 13 GB. Mã nguồn tự tải dữ liệu từ Hugging Face.

## Nguồn

| Mục | Giá trị |
| --- | --- |
| Bộ dữ liệu | RICO-Screen2Words |
| Đường dẫn | https://huggingface.co/datasets/rootsautomation/RICO-Screen2Words |
| Đường dẫn sau chuyển hướng | https://huggingface.co/datasets/bevaya/RICO-Screen2Words |
| Revision đã ghim | `fcd10c2cda2538ed71b1028984675fa29854283b` (khai báo trong `configs/config.yaml`) |
| Giấy phép | CC-BY-4.0 — https://creativecommons.org/licenses/by/4.0/ |
| Quy mô | 22.417 màn hình từ 6.269 ứng dụng Android |
| Chia tập | train 15.743 / val 2.364 / test 4.310 màn hình |
| Mỗi mẫu gồm | ảnh chụp màn hình, cây giao diện (view hierarchy), siêu dữ liệu ứng dụng, 5 câu tóm tắt tiếng Anh |

## Trích dẫn

- Biplab Deka và cộng sự (2017). *Rico: A Mobile App Dataset for Building Data-Driven Design Applications*. UIST, tr. 845–854.
- Bryan Wang, Gang Li, Xin Zhou, Zhourong Chen, Tovi Grossman và Yang Li (2021). *Screen2Words: Automatic Mobile UI Summarization with Multimodal Learning*. UIST, tr. 498–510.

## Cách tải và tái tạo dữ liệu

Không cần tải dữ liệu thủ công. Sau khi cài môi trường theo `README.md`, chạy các lệnh sau từ thư mục gốc:

```powershell
python -X utf8 scripts/01_inspect_dataset.py   # kiểm tra cấu trúc dữ liệu, ghim revision
python -X utf8 scripts/02_build_dataset.py     # tải về data/raw, dựng ảnh, SQLite, EDA
python -X utf8 scripts/03_embed.py             # tính embedding CLIP và chỉ mục FAISS
python -X utf8 eval/run_eval.py                # đánh giá, ghi eval/results/
```

Dữ liệu được tải vào thư mục `data/`. Thư mục này nằm trong `.gitignore` nên không có trong bài nộp.

Các kết quả đã chạy sẵn đều có trong mã nguồn: `eval/results/*.json` và `docs/*.md`. Nhờ đó có thể đối chiếu số liệu với báo cáo mà không cần chạy lại toàn bộ quy trình.

## Lưu ý sử dụng

Giấy phép CC-BY-4.0 yêu cầu ghi nguồn, dẫn giấy phép và nêu rõ các thay đổi so với dữ liệu gốc. Ảnh giao diện thuộc các ứng dụng của bên thứ ba và chỉ được dùng cho mục đích học tập, nghiên cứu.
