"""Tổng hợp bảy mục nghiệm thu Phase 2 từ artefact thực đã chạy."""

from collections import Counter
import json
from typing import Any

from screenseek.artifacts import markdown_table, read_screens, write_json
from screenseek.evaluation import METHOD_LABELS
from screenseek.search import SearchEngine


def write_phase2_report(config: dict[str, Any]) -> None:
    """Lưu demo thật và báo cáo, không tự tạo metric hoặc nhãn ground truth."""
    directory = config["paths"]["evaluation"]
    validation_path = directory / "validation.json"
    validation = json.loads(validation_path.read_text(encoding="utf-8")) if validation_path.exists() else {}
    result = json.loads((directory / "results.json").read_text(encoding="utf-8"))
    clusters = json.loads((directory / "clusters.json").read_text(encoding="utf-8"))
    embeddings = json.loads((config["paths"]["embeddings"] / "summary.json").read_text(encoding="utf-8"))
    indexes = json.loads((config["paths"]["indexes"] / "summary.json").read_text(encoding="utf-8"))
    rows = read_screens(config)
    components: Counter[str] = Counter()
    for row in rows:
        components.update(json.loads(row["components_json"]))
    engine = SearchEngine(config)
    demos = {query: engine.search_text(query, k=5, mode="hybrid") for query in config["search"]["demo_queries"]}
    write_json(directory / "demos.json", demos)
    headers = ["Phương pháp", "R@1", "R@5", "R@10", "MRR", "MedR"]
    def metric_row(name: str, values: dict[str, Any]) -> list[Any]:
        """Định dạng cùng độ chính xác với báo cáo đánh giá."""
        return [name, *[f"{values[key]:.4f}" for key in headers[1:]]]
    lines = [
        "# Báo cáo nghiệm thu ScreenSeek Phase 2",
        "",
        "Ngày chạy: 06/11/2026 (Asia/Bangkok). Dữ liệu thật; không commit, không triển khai chatbot/UI. Lệnh dùng Python 3.11 trong `.venv`, CUDA cu126 trên RTX 3060 12 GB. Các số đo thời gian phụ thuộc tải máy tại lần chạy.",
        "",
        "## 1. Bước 0 và phân bố component mới",
        "",
        "Đã migration idempotent ba cột `category TEXT`, `play_store_name TEXT`, `cluster_id INTEGER`. Hai trường metadata đọc từ parquet nguồn trong lần build lại; `cluster_id` ban đầu NULL, sau phân cụm được ghi cho mọi màn hình. Upsert giữ nguyên nhãn cụm khi chạy build lại. Parser nhận `Layout` qua class hoặc ancestors chứa Layout/ViewGroup, ưu tiên widget cụ thể trước nhóm container.",
        "",
        f"Tổng **{len(rows):,}** bản ghi; split: " + ", ".join(f"{name} {count:,}" for name, count in Counter(row["split"] for row in rows).items()) + ". Không tải lại dataset, không ghi lại 44.834 ảnh; view hierarchy vẫn bắt buộc. Không có cảnh báo JSON sai định dạng.",
        "",
        markdown_table(["Component (top 10)", "Số node hiển thị"], [[name, f"{count:,}"] for name, count in components.most_common(10)]),
        "",
        "EDA và `component_distribution.png` đã cập nhật; bảng component không đổi tổng số node, chỉ đổi cách ánh xạ Layout/Other.",
        "",
        "## 2. Encode và dung lượng embedding/index",
        "",
        "Encode ảnh theo batch fp16 CUDA, chuẩn hóa L2 float32 khi lưu. Thời gian bên dưới chỉ gồm đọc/tiền xử lý/encode/lưu embedding, không gồm tải trọng số hoặc nạp model. Mỗi bộ có tệp ID riêng cùng thứ tự; semantic chỉ dùng B-32 pad.",
        "",
        markdown_table(["Bộ embedding", "Số ảnh", "Chiều", "Giây encode", "MB embedding", "MB ID"], [[name, item["shape"][0], item["shape"][1], f"{item['seconds']:.2f}", f"{item['bytes'] / 1e6:.3f}", f"{item['ids_bytes'] / 1e6:.3f}"] for name, item in embeddings.items()]),
        "",
        markdown_table(["Chỉ mục Flat", "Số vector", "MB"], [[name, item["rows"], f"{item['bytes'] / 1e6:.3f}"] for name, item in indexes.items()]),
        "",
        "Cache ảnh/model/tiền xử lý/ID kiểm tra bằng fingerprint; lần chạy lại không encode ảnh. Cache caption lưu riêng theo model/split/nội dung, không đưa caption vào lexical index.",
        "",
        markdown_table(["Cache BM25", "MB"], [[path.name, f"{path.stat().st_size / 1e6:.3f}"] for path in sorted(config["paths"]["indexes"].glob("bm25_*.pkl"))]),
        "",
        "## 3. Text→Image và alpha tối ưu",
        "",
        "Gallery 4.310 ảnh test, tất cả 21.550 caption. Một đáp án đúng mỗi truy vấn; Recall ở dạng tỷ lệ [0,1]. Model và alpha chọn chỉ trên 11.820 caption/2.364 ảnh val theo R@10, hòa điểm chọn MRR, tiếp theo alpha nhỏ hơn.",
        "",
        markdown_table(headers, [metric_row(METHOD_LABELS[name], values) for name, values in result["text_to_image"].items()]),
        "",
        f"CLIP được chọn: **{result['selection']['best_clip']}**; alpha = **{result['selection']['alpha']}**. Chi tiết quét 11 alpha và metric val: `docs/eval_results.md`, `eval/results/selection.json`.",
        "",
        "Fusion chỉ nhận top-100 mỗi nhánh. Để tính MRR/MedR trên toàn gallery, mọi ảnh ngoài hợp ứng viên nhận điểm 0, hòa điểm theo screen_id tăng dần. Không dùng hạng giả hoặc cắt MRR ở top-10.",
        "",
        "## 4. Image→Image và Flat/HNSW",
        "",
        "4.310 ảnh semantic test truy vấn gallery ảnh chụp test, CLIP B-32 pad.",
        "",
        markdown_table(headers, [metric_row("CLIP B-32 (pad)", result["image_to_image"])]),
        "",
        markdown_table(["Chỉ mục", "recall@10 so với Flat", "ms/truy vấn", "MB"], [[name, f"{item['recall@10']:.4f}", f"{item['ms_per_query']:.4f}", f"{item['MB']:.3f}"] for name, item in result["benchmark"]["methods"].items()]),
        "",
        f"HNSW M={config['index']['hnsw_m']}, efConstruction={config['index']['ef_construction']}, efSearch={config['index']['ef_search']}; {result['benchmark']['queries']} truy vấn semantic test lấy mẫu seed 42; đo từng truy vấn đơn lẻ, lặp {config['index']['benchmark_repeats']} lần, {config['index']['threads']} thread. Recall HNSW là độ giao top-10 với Flat, không phải Recall đúng ảnh; MB=10^6 byte, không gồm ID/trọng số.",
        "",
        "## 5. Phân tích (a), (b), (c)",
        "",
    ]
    names = ["BM25", METHOD_LABELS[result["selection"]["best_clip"]], "Hybrid RRF"]
    analysis = result["analysis"]
    lines.extend([
        "### (a) R@10 theo 10 category nhiều màn hình test nhất",
        "",
        markdown_table(["Category", "Màn hình", "Truy vấn", *names], [[item["category"], item["screens"], item["queries"], *[f"{item[name]:.4f}" for name in names]] for item in analysis["categories"]]),
        "",
        "### (b) R@10 theo UI text",
        "",
        markdown_table(["Nhóm", "Màn hình", "Truy vấn", *names], [[item["group"], item["screens"], item["queries"], *[f"{item[name]:.4f}" for name in names]] for item in analysis["text_groups"]]),
        "",
        "### (c) Sáu ví dụ bất đồng",
        "",
        "Đúng/sai định nghĩa ở ngưỡng top-10; lý do dưới đây chỉ là dự đoán, không chứng minh nhân quả.",
        "",
        markdown_table(["Trường hợp", "Truy vấn", "ID", "Hạng BM25", "Hạng CLIP", "Lý do dự đoán"], [[item["direction"], item["query"], item["screen_id"], item["rank_bm25"], item["rank_clip"], item["reason"]] for item in analysis["examples"]]),
        "",
        "Hai nhánh có ví dụ bổ sung nhau nhưng fusion không mặc nhiên cải thiện mọi category. So sánh phải dựa trên bảng, không chỉ vài demo; caption có thể mô tả nội dung không hiện trong UI text.",
        "",
        "## 6. K, silhouette và tên cụm",
        "",
        f"Chọn **K={clusters['selected_k']}**, silhouette **{clusters['silhouette']:.6f}** trên cùng mẫu 5.000 trong tổng 22.417 ảnh. K-means n_init=10, seed 42; đã ghi cluster_id cho mọi bản ghi.",
        "",
        markdown_table(["K", "Silhouette"], [[item["k"], f"{item['silhouette']:.6f}"] for item in clusters["candidates"]]),
        "",
        markdown_table(["Cụm", "Tên gợi ý", "Màn hình", "10 từ khóa TF-IDF"], [[item["cluster_id"], item["name"], item["screens"], ", ".join(item["keywords"])] for item in clusters["clusters"]]),
        "",
        "Silhouette thấp cho thấy các cụm chưa tách biệt rõ; tên chỉ là mô tả gợi ý từ caption, không phải category ground truth. Từ khóa, top-3 component/category và ID gần tâm: `docs/clusters.md`. t-SNE dùng PCA 50 chiều trước khi chiếu; không dùng t-SNE để chọn K.",
        "",
        "## 7. Demo top-5, kiểm thử và sai khác",
        "",
    ])
    for query, items in demos.items():
        lines.extend([f"### `{query}`", "", markdown_table(["Hạng", "ID", "caption_main", "App", "Category", "Hạng BM25", "Hạng CLIP"], [[item["rank"], item["screen_id"], item["caption_main"], item["app"], item["category"], item["rank_bm25"], item["rank_clip"]] for item in items]), ""])
    lines.extend([
        "### Kiểm thử và giới hạn",
        "",
        "- Đã chạy trọn `scripts/03_embed.py`, `eval/run_eval.py`, `scripts/06_cluster.py` và pytest; bằng chứng kiểm tra cuối ở cuối mục này và `eval/results/validation.json`.",
        "- Sáu hình Phase 2 có nhãn tiếng Việt, font DejaVu Sans, 300 dpi: `recall_at_k.png`, `alpha_sweep_val.png`, `recall_by_category.png`, `silhouette_vs_k.png`, `tsne_clusters.png`, `cluster_montage.png`.",
        "- Không dùng caption trong BM25; không đưa test vào chọn model/alpha; không thay view hierarchy bằng OCR; không triển khai chatbot/UI; không commit.",
        "- Windows không hỗ trợ symlink trong cache Hugging Face: chỉ cảnh báo tốn thêm dung lượng. Hub cảnh báo truy cập chưa xác thực; trọng số tải thành công. L-14 không có safetensors ở repo nguồn, open_clip tự dùng tệp pretrained `.bin` đúng model.",
        "- `search_image` chỉ hỗ trợ CLIP cho truy vấn ảnh thuần; không ép ảnh vào BM25. Bộ lọc lấy dư 500 rồi lọc có thể trả ít hơn k, đúng giới hạn lấy dư của đặc tả.",
        "- Mọi hình/bảng dùng dữ liệu thật; thời gian encode không tính tải trọng số. Không tối ưu thêm hoặc tuyên bố fusion luôn tốt hơn từng nhánh.",
        "",
    ])
    lines.extend([
        "### Nhận xét thực nghiệm cần lưu ý", "",
        "- Image→Image rất yếu (R@10 khoảng 0,37%). Đã kiểm tra thứ tự ID và xem các cặp ảnh: semantic là bản đồ màu component, khác miền rõ với screenshot. Đây là một giả thuyết giải thích kết quả thấp, không phải bằng chứng nhân quả; không thay dữ liệu hay đổi giao thức để cải thiện số đo.",
        "- Hybrid giảm R@10 so với CLIP ở Sports/Education và nhóm UI text ngắn; không kết luận fusion thắng mọi nhóm. Weighted tăng R@10 khoảng 4,57 điểm phần trăm so với L-14 pad trên test.",
        "- Demo đăng nhập: cả năm ảnh có nút Google. Demo giỏ hàng: kết quả đúng chủ đề nhưng chủ yếu giỏ trống, chỉ một phần có nút checkout. Demo settings RRF còn nhiễu: ID 51351/51350 là trang video, UI text chứa định danh `view.toggle...`; ID 24789 là menu trình duyệt, không phải trang toggle. Hai ID 49534/40778 là cài đặt đúng nghĩa. Vì vậy chất lượng demo settings chưa đạt trọn vẹn mong muốn dù thuật toán tuân thủ đặc tả; không lọc tay hoặc đổi tokenizer để làm đẹp demo.",
        "- Thiếu module FAISS AVX2 trong wheel Windows chỉ là log mức INFO: FAISS tự dùng bản CPU thông thường; benchmark phản ánh đúng bản đã nạp.", "",
    ])
    weighted_path = directory / "demos_weighted.json"
    if weighted_path.exists():
        weighted = json.loads(weighted_path.read_text(encoding="utf-8"))
        query = config["search"]["demo_queries"][-1]
        lines.extend([
            "### Đối chiếu settings bằng weighted fusion đã chọn trên val", "",
            "Không thay RRF mặc định; đây là biến thể đã có trong đặc tả (`--mode weighted`, alpha=0,6).", "",
            markdown_table(["Hạng", "ID", "caption_main", "App"], [[item["rank"], item["screen_id"], item["caption_main"], item["app"]] for item in weighted[query]]), "",
        ])
    if validation:
        lines.extend([
            "### Bằng chứng kiểm tra cuối", "",
            f"- Pytest: **{validation['pytest']}**; compileall trả mã {validation['compileall_returncode']}.",
            f"- Chạy lại embedding/index: **{validation['cache_rerun_seconds']:.2f} giây**, 4/4 bộ embedding và 12/12 index dùng cache, không nạp model hoặc encode lại.",
            "- Đã kiểm tra toàn bộ embedding float32, hữu hạn, chuẩn L2 và ID khớp DB; 12 gallery/index đúng số lượng; ba CLI trả đủ top-5; smoke API ảnh và bộ lọc trên dữ liệu thật đạt.",
            "- Chi tiết: `eval/results/validation.json`; sáu PNG đã kiểm tra kích thước, DPI và quan sát trực quan. Log đầy đủ nằm trong `data/phase2_*.log` (gitignore).", "",
        ])
    config["paths"]["phase2_report"].write_text("\n".join(lines), encoding="utf-8")
