# Fixture view hierarchy thực

Đây là các chuỗi JSON `view_hierarchy` đầy đủ, không chỉnh sửa, lấy bằng
streaming từ `rootsautomation/RICO-Screen2Words` tại revision
`fcd10c2cda2538ed71b1028984675fa29854283b` ngày 06/11/2026 (Asia/Bangkok).
Định danh repository ban đầu tự chuyển hướng sang `bevaya/RICO-Screen2Words`.

- `train_2.json`: split train, screenId 2.
- `val_23.json`: split val, screenId 23.
- `test_126.json`: split test, screenId 126.

Chỉ bổ sung ký tự xuống dòng cuối tệp; không kèm ảnh chụp màn hình. Dataset
nguồn công bố giấy phép CC BY 4.0. Kết quả parser kỳ vọng được cố định trong
`test_vh_parser.py`. Nội dung nguồn trong fixture giữ nguyên, không dịch dữ liệu.
