# Latency tìm kiếm gallery all

22,417 màn hình; CLIP l14_pad; α=0.6; k=12; NVIDIA GeForce RTX 3060.

Mỗi mode có 50 truy vấn test khác nhau, lấy mẫu không hoàn lại với seed 42. Warm-up model, BM25 và FlatIP trước khi bấm giờ; chạy tuần tự, đồng bộ CUDA hai phía.
Text gồm encode, truy hồi, fusion, bổ sung metadata; image gồm mở/giải mã ảnh, tiền xử lý, encode và truy hồi. Không gồm HTTP, render Gradio hoặc API OpenAI.

| Loại | Mode | Truy vấn | p50 (ms) | p95 (ms) |
| --- | --- | --- | --- | --- |
| text | hybrid | 50 | 12.76 | 19.39 |
| text | rrf | 50 | 12.45 | 19.19 |
| text | bm25 | 50 | 0.80 | 1.46 |
| text | clip | 50 | 11.22 | 18.92 |
| image | clip | 50 | 36.31 | 38.71 |

Thời điểm: 2026-11-06T03:31:44.971787+07:00. Mẫu thô: `eval/results/latency.json`. Đây là phép đo warm đơn người dùng, không phải tải đồng thời.
