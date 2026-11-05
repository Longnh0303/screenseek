"""Đánh giá đầy đủ caption, chọn tham số chỉ trên val và lưu bằng chứng."""

import json
import logging
from pathlib import Path
import time
from typing import Any

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np
import torch
from threadpoolctl import threadpool_limits

from screenseek.artifacts import fingerprint, markdown_table, read_screens, write_json
from screenseek.embed import ClipEncoder
from screenseek.index import benchmark_indexes
from screenseek.lexical import load_lexical, tokenize
from screenseek.metrics import retrieval_metrics, target_ranks
from screenseek.search import rrf, weighted_fusion

LOGGER = logging.getLogger(__name__)
METHOD_LABELS = {"bm25": "BM25", "b32_pad": "CLIP B-32 (pad)", "b32_crop": "CLIP B-32 (crop)", "l14_pad": "CLIP L-14 (pad)", "hybrid": "Hybrid RRF", "weighted": "Weighted fusion"}


def query_data(rows: list[dict[str, Any]]) -> tuple[list[str], np.ndarray]:
    """Dùng mọi caption, kể cả trùng nhau, và đúng màn hình chứa caption."""
    texts, targets = [], []
    for position, row in enumerate(rows):
        captions = json.loads(row["captions_json"])
        if len(captions) != 5:
            raise ValueError(f"Expected five captions: {row['screen_id']}")
        texts.extend(captions)
        targets.extend([position] * len(captions))
    return texts, np.asarray(targets, dtype=np.int64)


def text_vectors(config: dict[str, Any], encoder: ClipEncoder, texts: list[str], split: str) -> np.ndarray:
    """Cache embedding truy vấn theo model và nội dung caption theo thứ tự."""
    path = config["paths"]["embeddings"] / f"text_{encoder.tag}_{split}.npy"
    signature = fingerprint([config["embedding"]["models"][encoder.tag], texts])
    metadata_path = path.with_suffix(".json")
    if path.exists() and metadata_path.exists() and json.loads(metadata_path.read_text())["signature"] == signature:
        return np.load(path, mmap_mode="r")
    started = time.perf_counter()
    vectors = encoder.encode_text(texts)
    np.save(path, vectors)
    write_json(metadata_path, {"signature": signature, "seconds": time.perf_counter() - started, "bytes": path.stat().st_size})
    return vectors


def rank_batches(config: dict[str, Any], texts: list[str], targets: np.ndarray, scorer: Any) -> dict[str, np.ndarray]:
    """Tính hạng chính xác toàn gallery và giữ top ứng viên cho fusion."""
    ranks, positions, top_scores = [], [], []
    batch_size = config["evaluation"]["batch_size"]
    count = config["search"]["candidates"]
    for offset in range(0, len(texts), batch_size):
        scores = scorer(offset, min(offset + batch_size, len(texts)))
        ranks.append(target_ranks(scores, targets[offset:offset + batch_size]))
        order = np.argsort(-scores, axis=1, kind="stable")[:, :count]
        positions.append(order)
        top_scores.append(np.take_along_axis(scores, order, axis=1))
    return {"ranks": np.concatenate(ranks), "positions": np.concatenate(positions), "scores": np.concatenate(top_scores)}


def base_evaluations(config: dict[str, Any], all_rows: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, np.ndarray]]]:
    """Chạy BM25 và ba biến thể CLIP trên val/test, không dùng test để chọn."""
    results: dict[str, dict[str, dict[str, np.ndarray]]] = {"val": {}, "test": {}}
    directory = config["paths"]["evaluation"]
    directory.mkdir(parents=True, exist_ok=True)
    split_data = {}
    for split in results:
        rows = [row for row in all_rows if row["split"] == split]
        texts, targets = query_data(rows)
        split_data[split] = rows, texts, targets
        lexical = load_lexical(config, rows, split)
        signature = fingerprint([[(row["screen_id"], row["ui_text"], row["play_store_name"], row["captions_json"]) for row in rows], config["search"]])
        path = directory / f"base_bm25_{split}.npz"
        if path.exists() and str(np.load(path)["signature"]) == signature:
            results[split]["bm25"] = dict(np.load(path))
        else:
            LOGGER.info("Evaluating BM25: %s, %d queries", split, len(texts))
            result = rank_batches(config, texts, targets, lambda start, end: lexical.scores(texts[start:end]))
            np.savez_compressed(path, **result, signature=signature)
            results[split]["bm25"] = result
    for tag, variants in (("b32", ["pad", "crop"]), ("l14", ["pad"])):
        encoder = None
        for split, (rows, texts, targets) in split_data.items():
            query_vectors = None
            for variant in variants:
                name = f"{tag}_{variant}"
                image_path = config["paths"]["embeddings"] / f"{name}.npy"
                metadata = json.loads(image_path.with_suffix(".json").read_text())
                signature = fingerprint([metadata["signature"], texts, [row["screen_id"] for row in rows], config["search"]["candidates"]])
                path = directory / f"base_{name}_{split}.npz"
                if path.exists() and str(np.load(path)["signature"]) == signature:
                    results[split][name] = dict(np.load(path))
                    continue
                if encoder is None:
                    encoder = ClipEncoder(config, tag)
                if query_vectors is None:
                    query_vectors = text_vectors(config, encoder, texts, split)
                image_ids = np.load(image_path.with_name(name + "_ids.npy"))
                positions = {int(screen_id): position for position, screen_id in enumerate(image_ids)}
                images = np.ascontiguousarray(np.load(image_path, mmap_mode="r")[[positions[row["screen_id"]] for row in rows]])
                LOGGER.info("Evaluating %s: %s, %d queries", name, split, len(texts))
                result = rank_batches(config, texts, targets, lambda start, end: query_vectors[start:end] @ images.T)
                np.savez_compressed(path, **result, signature=signature)
                results[split][name] = result
        del encoder
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    return results


def fusion_ranks(config: dict[str, Any], lexical: dict[str, np.ndarray], visual: dict[str, np.ndarray], targets: np.ndarray, alpha: float | None = None) -> np.ndarray:
    """Fusion top-100; điểm 0 ngoài hợp ứng viên, hòa điểm theo ID toàn gallery."""
    output = np.zeros(len(targets), dtype=np.int64)
    for position, target in enumerate(targets):
        bm25 = list(zip(lexical["positions"][position].tolist(), lexical["scores"][position].tolist()))
        clip = list(zip(visual["positions"][position].tolist(), visual["scores"][position].tolist()))
        ranking = rrf([bm25, clip], config["search"]["rrf_k"]) if alpha is None else weighted_fusion(bm25, clip, alpha)
        target_score = dict(ranking).get(int(target), 0.0)
        positive = [(candidate, score) for candidate, score in ranking if score > 0]
        if target_score == 0:
            output[position] = 1 + len(positive) + int(target) - sum(candidate < target for candidate, _ in positive)
        else:
            output[position] = 1 + sum(score > target_score or (score == target_score and candidate < target) for candidate, score in positive)
    return output


def analysis_results(config: dict[str, Any], rows: list[dict[str, Any]], texts: list[str], targets: np.ndarray, ranks: dict[str, np.ndarray], best_clip: str) -> dict[str, Any]:
    """Phân tầng category/UI text và lấy ví dụ bất đồng tại ngưỡng top-10."""
    from collections import Counter
    methods = ["bm25", best_clip, "hybrid"]
    def summarize(mask: np.ndarray) -> dict[str, Any]:
        """Tóm tắt R@10 theo đúng số truy vấn của mỗi nhóm."""
        return {"screens": int(mask.sum()), "queries": int(mask[targets].sum()), **{METHOD_LABELS[method]: retrieval_metrics(ranks[method][mask[targets]])["R@10"] for method in methods}}
    categories = Counter(row["category"] or "Không rõ" for row in rows)
    category_results = []
    for category, _ in categories.most_common(config["evaluation"]["top_categories"]):
        mask = np.array([(row["category"] or "Không rõ") == category for row in rows])
        category_results.append({"category": category, **summarize(mask)})
    short = np.array([len(row["ui_text"] or "") < config["evaluation"]["short_text_chars"] for row in rows])
    groups = [{"group": "Rỗng/ngắn (<50 ký tự)", **summarize(short)}, {"group": "Dài (≥50 ký tự)", **summarize(~short)}]
    examples = []
    lexical_ranks, visual_ranks = ranks["bm25"], ranks[best_clip]
    for direction, mask in (("CLIP đúng, BM25 sai", (visual_ranks <= 10) & (lexical_ranks > 10)), ("BM25 đúng, CLIP sai", (lexical_ranks <= 10) & (visual_ranks > 10))):
        chosen = set()
        for position in np.flatnonzero(mask):
            row = rows[targets[position]]
            if row["screen_id"] in chosen:
                continue
            overlap = sorted(set(tokenize(texts[position])) & set(tokenize(row["ui_text"] + " " + (row["play_store_name"] or ""))))
            reason = ("Caption mô tả bố cục/hình ảnh; UI text thiếu hoặc ít từ trùng, CLIP có thể tận dụng ngữ nghĩa thị giác." if direction.startswith("CLIP") else "Caption trùng từ hiển thị/tên app; CLIP có thể nhầm các bố cục thị giác tương tự.")
            examples.append({"direction": direction, "query": texts[position], "screen_id": row["screen_id"], "rank_bm25": int(lexical_ranks[position]), "rank_clip": int(visual_ranks[position]), "ui_text_chars": len(row["ui_text"]), "overlap": overlap, "reason": reason + " Đây là giả thuyết, không phải kết luận nhân quả."})
            chosen.add(row["screen_id"])
            if len(chosen) == config["evaluation"]["examples_per_direction"]:
                break
    return {"categories": category_results, "text_groups": groups, "examples": examples}


def save_figure(config: dict[str, Any], figure: Any, name: str) -> None:
    """Lưu biểu đồ đúng font tiếng Việt và DPI cấu hình."""
    directory = config["paths"]["figures"]
    directory.mkdir(parents=True, exist_ok=True)
    figure.tight_layout()
    figure.savefig(directory / name, dpi=config["figures"]["dpi"], bbox_inches="tight")
    plt.close(figure)


def write_evaluation_outputs(config: dict[str, Any], metrics: dict[str, Any], sweep: list[dict[str, Any]], selection: dict[str, Any], analysis: dict[str, Any], image_metrics: dict[str, Any], benchmark: dict[str, Any]) -> None:
    """Sinh báo cáo Markdown và ba hình so sánh truy hồi."""
    plt.rcParams["font.family"] = config["figures"]["font_family"]
    headers = ["Phương pháp", "R@1", "R@5", "R@10", "MRR", "MedR"]
    table_rows = [[METHOD_LABELS[method], *[f"{values[key]:.4f}" for key in headers[1:]]] for method, values in metrics.items()]
    report = [
        "# Kết quả đánh giá Phase 2",
        "",
        "## Giao thức",
        "",
        "Gallery test gồm 4.310 màn hình; toàn bộ 21.550 caption là truy vấn độc lập, một đáp án đúng mỗi truy vấn. Caption không tham gia BM25 (chỉ UI text + play_store_name). Gallery val độc lập gồm 2.364 màn hình/11.820 caption. ID tăng dần là quy tắc hòa điểm.",
        "",
        "BM25 và CLIP tính hạng đầy đủ trên gallery. Fusion chỉ tính điểm từ top-100 mỗi nhánh; mọi ảnh ngoài hợp ứng viên có điểm 0. Khi tính MRR/MedR, danh sách được mở rộng toàn gallery, hòa điểm theo screen_id tăng dần. Nhờ đó mọi đáp án có hạng chính xác trong thứ tự toàn gallery của phép fusion top-100; không gán hạng giả hoặc cắt MRR ở top-10.",
        "",
        "## Text→Image",
        "",
        markdown_table(headers, table_rows),
        "",
        f"Model CLIP chọn chỉ trên val theo R@10: **{selection['best_clip']}**. Alpha tối ưu: **{selection['alpha']}** (hòa R@10 chọn MRR lớn hơn, sau đó alpha nhỏ hơn). Không chọn model/alpha trên test.",
        "",
        "### Quét alpha trên val",
        "",
        markdown_table(["α", "R@10", "MRR"], [[item["alpha"], f"{item['R@10']:.4f}", f"{item['MRR']:.4f}"] for item in sweep]),
        "",
        "## Image→Image",
        "",
        "Truy vấn là 4.310 ảnh semantic test; gallery là ảnh chụp test, CLIP B-32 pad; dùng toàn bộ gallery để tính hạng.",
        "",
        markdown_table(headers, [["CLIP B-32 (pad)", *[f"{image_metrics[key]:.4f}" for key in headers[1:]]]]),
        "",
        "## Flat và HNSW",
        "",
        f"Đo {benchmark['queries']} truy vấn semantic test, từng truy vấn đơn lẻ, {benchmark['threads']} thread; recall@10 là độ giao top-10 với Flat, không phải Recall đúng màn hình. MB dùng 10^6 byte, chỉ gồm index.",
        "",
        markdown_table(["Chỉ mục", "recall@10 so với Flat", "ms/truy vấn", "MB"], [[name, f"{item['recall@10']:.4f}", f"{item['ms_per_query']:.4f}", f"{item['MB']:.2f}"] for name, item in benchmark["methods"].items()]),
        "",
        "## (a) Theo 10 category nhiều màn hình test nhất",
        "",
    ]
    method_names = ["BM25", METHOD_LABELS[selection["best_clip"]], "Hybrid RRF"]
    report.append(markdown_table(["Category", "Màn hình", "Truy vấn", *method_names], [[item["category"], item["screens"], item["queries"], *[f"{item[name]:.4f}" for name in method_names]] for item in analysis["categories"]]))
    report.extend(["", "## (b) Theo độ dài UI text", "", markdown_table(["Nhóm", "Màn hình", "Truy vấn", *method_names], [[item["group"], item["screens"], item["queries"], *[f"{item[name]:.4f}" for name in method_names]] for item in analysis["text_groups"]]), "", "## (c) Ví dụ bổ sung giữa hai nhánh", "", markdown_table(["Trường hợp", "Truy vấn", "ID", "Hạng BM25", "Hạng CLIP", "Từ trùng", "Lý do dự đoán"], [[item["direction"], item["query"], item["screen_id"], item["rank_bm25"], item["rank_clip"], ", ".join(item["overlap"]), item["reason"]] for item in analysis["examples"]]), "", "Đúng/sai ở phần (c) được định nghĩa theo top-10. Những nguyên nhân trên là diễn giải dự đoán, không suy ra nhân quả từ metric. Các category giữ nguyên tên trong dữ liệu nguồn; mọi nhãn thuyết minh dùng tiếng Việt.", ""])
    config["paths"]["eval_report"].write_text("\n".join(report), encoding="utf-8")
    figure, axes = plt.subplots(figsize=(12, 6))
    locations = np.arange(len(metrics))
    for offset, cutoff in enumerate(config["evaluation"]["recall_k"]):
        axes.bar(locations + (offset - 1) * 0.25, [values[f"R@{cutoff}"] for values in metrics.values()], 0.25, label=f"Recall@{cutoff}")
    axes.set_xticks(locations, [METHOD_LABELS[name] for name in metrics], rotation=15)
    axes.set(ylabel="Tỷ lệ truy hồi", xlabel="Phương pháp", title="Text→Image trên toàn bộ caption test")
    axes.legend()
    save_figure(config, figure, "recall_at_k.png")
    figure, axes = plt.subplots(figsize=(9, 5))
    axes.plot([item["alpha"] for item in sweep], [item["R@10"] for item in sweep], marker="o")
    axes.axvline(selection["alpha"], linestyle="--", color="tab:red", label=f"α chọn = {selection['alpha']}")
    axes.set(xlabel="Trọng số CLIP (α)", ylabel="Recall@10", title="Chọn trọng số fusion trên split val")
    axes.legend()
    save_figure(config, figure, "alpha_sweep_val.png")
    figure, axes = plt.subplots(figsize=(13, 7))
    locations = np.arange(len(analysis["categories"]))
    for offset, name in enumerate(method_names):
        axes.bar(locations + (offset - 1) * 0.25, [item[name] for item in analysis["categories"]], 0.25, label=name)
    axes.set_xticks(locations, [item["category"] for item in analysis["categories"]], rotation=30, ha="right")
    axes.set(xlabel="Category của màn hình test", ylabel="Recall@10", title="Truy hồi theo 10 category nhiều màn hình nhất")
    axes.legend()
    save_figure(config, figure, "recall_by_category.png")


def run_evaluation(config: dict[str, Any]) -> dict[str, Any]:
    """Chạy toàn bộ đánh giá và xuất artefact tái lập cho báo cáo cuối."""
    started = time.perf_counter()
    with threadpool_limits(limits=config["index"]["threads"]):
        all_rows = read_screens(config)
        base = base_evaluations(config, all_rows)
        val_rows = [row for row in all_rows if row["split"] == "val"]
        _, val_targets = query_data(val_rows)
        val_metrics = {name: retrieval_metrics(result["ranks"]) for name, result in base["val"].items()}
        metric = config["evaluation"]["selection_metric"]
        best_clip = max(("b32_pad", "b32_crop", "l14_pad"), key=lambda name: (val_metrics[name][metric], val_metrics[name]["MRR"]))
        sweep = []
        for alpha in config["evaluation"]["alphas"]:
            ranks = fusion_ranks(config, base["val"]["bm25"], base["val"][best_clip], val_targets, alpha)
            sweep.append({"alpha": alpha, **retrieval_metrics(ranks, gallery_size=len(val_rows))})
        best = max(sweep, key=lambda item: (item[metric], item["MRR"], -item["alpha"]))
        selection = {"best_clip": best_clip, "alpha": best["alpha"], "selected_on": "val", "selection_metric": metric, "val_metrics": val_metrics}
        write_json(config["paths"]["evaluation"] / "selection.json", selection)
        test_rows = [row for row in all_rows if row["split"] == "test"]
        texts, targets = query_data(test_rows)
        ranks = {name: result["ranks"] for name, result in base["test"].items()}
        ranks["hybrid"] = fusion_ranks(config, base["test"]["bm25"], base["test"][best_clip], targets)
        ranks["weighted"] = fusion_ranks(config, base["test"]["bm25"], base["test"][best_clip], targets, best["alpha"])
        metrics = {name: retrieval_metrics(values, config["evaluation"]["recall_k"], len(test_rows)) for name, values in ranks.items()}
        ids = np.load(config["paths"]["embeddings"] / "b32_pad_ids.npy")
        semantic_ids = np.load(config["paths"]["embeddings"] / "b32_pad_semantic_ids.npy")
        positions = {int(screen_id): position for position, screen_id in enumerate(ids)}
        semantic_positions = {int(screen_id): position for position, screen_id in enumerate(semantic_ids)}
        images = np.ascontiguousarray(np.load(config["paths"]["embeddings"] / "b32_pad.npy", mmap_mode="r")[[positions[row["screen_id"]] for row in test_rows]])
        semantic = np.ascontiguousarray(np.load(config["paths"]["embeddings"] / "b32_pad_semantic.npy", mmap_mode="r")[[semantic_positions[row["screen_id"]] for row in test_rows]])
        image_result = rank_batches(config, [""] * len(test_rows), np.arange(len(test_rows)), lambda start, end: semantic[start:end] @ images.T)
        image_metrics = retrieval_metrics(image_result["ranks"])
        analysis = analysis_results(config, test_rows, texts, targets, ranks, best_clip)
        benchmark = benchmark_indexes(config)
        result = {"text_to_image": metrics, "image_to_image": image_metrics, "selection": selection, "alpha_sweep": sweep, "analysis": analysis, "benchmark": benchmark, "seconds": time.perf_counter() - started, "test_screens": len(test_rows), "test_queries": len(texts)}
        np.savez_compressed(config["paths"]["evaluation"] / "test_ranks.npz", **ranks, image_to_image=image_result["ranks"], targets=targets)
        write_json(config["paths"]["evaluation"] / "results.json", result)
        write_evaluation_outputs(config, metrics, sweep, selection, analysis, image_metrics, benchmark)
        LOGGER.info("Evaluation completed: %s", metrics)
        return result
