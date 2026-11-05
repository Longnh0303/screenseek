"""Đánh giá bổ sung, không ghi đè số liệu hoặc giao thức của Phase 2."""

from collections import Counter
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
from threadpoolctl import threadpool_limits

from screenseek.artifacts import markdown_table, read_screens, write_json
from screenseek.embed import embedding_signature


def same_app_metrics(order: np.ndarray, query_positions: np.ndarray, apps: np.ndarray) -> dict[str, float]:
    """Tính P@5/P@10 và AP@10 với mẫu số min(số liên quan, 10)."""
    relevant = apps[order] == apps[query_positions, None]
    counts = Counter(apps.tolist())
    totals = np.asarray([counts[apps[position]] - 1 for position in query_positions])
    precision = np.cumsum(relevant, axis=1) / np.arange(1, order.shape[1] + 1)
    return {"P@5": float(np.mean(relevant[:, :5].mean(axis=1))),
            "P@10": float(np.mean(relevant[:, :10].mean(axis=1))),
            "mAP@10": float(np.mean(np.sum(precision[:, :10] * relevant[:, :10], axis=1) / np.minimum(totals, 10)))}


def random_same_app_baseline(relevant_counts: np.ndarray, gallery_size: int) -> dict[str, float]:
    """Kỳ vọng giải tích của xếp hạng ngẫu nhiên không hoàn lại, đã bỏ self."""
    probability = relevant_counts / gallery_size
    pair_probability = relevant_counts * (relevant_counts - 1) / (gallery_size * (gallery_size - 1))
    ranks = np.arange(1, 11)
    expected_ap = ((probability[:, None] + (ranks - 1) * pair_probability[:, None]) / ranks).sum(axis=1) / np.minimum(relevant_counts, 10)
    return {"P@5": float(probability.mean()), "P@10": float(probability.mean()), "mAP@10": float(expected_ap.mean())}


def evaluate_same_app(config: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Truy vấn mọi ảnh test có ít nhất một màn hình cùng app khác trong test."""
    test_mask = np.asarray([row["split"] == "test" for row in rows])
    test_rows = [row for row in rows if row["split"] == "test"]
    apps = np.asarray([row["app_package"] for row in test_rows])
    counts = Counter(apps.tolist())
    query_positions = np.asarray([position for position, app in enumerate(apps) if counts[app] >= 2])
    if not len(query_positions):
        raise ValueError("No valid same-app queries")
    metrics = {}
    for name in ("b32_pad", "l14_pad"):
        path = config["paths"]["embeddings"] / f"{name}.npy"
        ids = np.load(path.with_name(name + "_ids.npy"))
        if not np.array_equal(ids, [row["screen_id"] for row in rows]):
            raise ValueError(f"Embedding ID order mismatch: {name}")
        manifest = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        if manifest["signature"] != embedding_signature(config, rows, name.split("_")[0], "pad", False):
            raise ValueError(f"Embedding fingerprint mismatch: {name}")
        vectors = np.asarray(np.load(path, mmap_mode="r")[test_mask], dtype=np.float32)
        rankings = []
        with threadpool_limits(limits=config["index"]["threads"]):
            for offset in range(0, len(query_positions), config["evaluation"]["batch_size"]):
                selected = query_positions[offset:offset + config["evaluation"]["batch_size"]]
                scores = vectors[selected] @ vectors.T
                scores[np.arange(len(selected)), selected] = -np.inf
                order = np.argsort(-scores, axis=1, kind="stable")[:, :10]
                if np.any(order == selected[:, None]):
                    raise ValueError("Self match leaked into same-app ranking")
                rankings.append(order)
        metrics[name] = same_app_metrics(np.concatenate(rankings), query_positions, apps)
    relevant_counts = np.asarray([counts[apps[position]] - 1 for position in query_positions])
    metrics["random_analytic"] = random_same_app_baseline(relevant_counts, len(test_rows) - 1)
    return {"protocol": "Ảnh chụp test → các ảnh chụp test khác; loại chính truy vấn; liên quan khi cùng app_package",
            "ap_denominator": "min(number_of_relevant_gallery_screens, 10)", "queries": len(query_positions),
            "test_screens": len(test_rows), "gallery_per_query": len(test_rows) - 1,
            "eligible_apps": sum(count >= 2 for count in counts.values()),
            "query_screen_ids": [test_rows[position]["screen_id"] for position in query_positions], "metrics": metrics}


def bootstrap_metrics(ranks: dict[str, np.ndarray], screens: int, iterations: int = 1000, seed: int = 42) -> dict[str, Any]:
    """Bootstrap ghép cặp theo màn hình, luôn giữ năm caption trong một block."""
    contributions = {}
    for method, values in ranks.items():
        if values.shape != (screens * 5,) or np.any(values <= 0):
            raise ValueError("Expected five positive ranks per screen")
        blocks = values.reshape(screens, 5)
        contributions[method] = np.stack([(blocks <= 10).mean(axis=1), (1 / blocks).mean(axis=1)], axis=1)
    generator = np.random.default_rng(seed)
    bootstraps = {method: np.empty((iterations, 2)) for method in ranks}
    for iteration in range(iterations):
        selected = generator.integers(0, screens, size=screens)
        for method, values in contributions.items():
            bootstraps[method][iteration] = values[selected].mean(axis=0)

    def interval(samples: np.ndarray, point: np.ndarray) -> dict[str, Any]:
        """Lấy CI percentile hai phía 95% cho hai metric."""
        return {metric: {"estimate": float(point[position]), "low": float(np.percentile(samples[:, position], 2.5)),
                         "high": float(np.percentile(samples[:, position], 97.5))} for position, metric in enumerate(("R@10", "MRR"))}

    methods = {method: interval(bootstraps[method], values.mean(axis=0)) for method, values in contributions.items()}
    differences = {}
    for reference in ("l14_pad", "bm25"):
        differences[f"weighted_minus_{reference}"] = interval(bootstraps["weighted"] - bootstraps[reference],
                                                             (contributions["weighted"] - contributions[reference]).mean(axis=0))
    return {"screens": screens, "queries_per_screen": 5, "iterations": iterations, "seed": seed,
            "method": "Bootstrap percentile ghép cặp theo block màn hình, CI 95%", "methods": methods, "differences": differences}


def run_supplement(config: dict[str, Any]) -> dict[str, Any]:
    """Lưu tệp bổ sung riêng, giữ nguyên kết quả semantic âm tính của Phase 2."""
    rows = read_screens(config)
    output = config["paths"]["evaluation"]
    same_app = evaluate_same_app(config, rows)
    write_json(output / "same_app_retrieval.json", same_app)
    test_rows = [row for row in rows if row["split"] == "test"]
    source = output / "test_ranks.npz"
    with np.load(source) as archive:
        if not np.array_equal(archive["targets"], np.repeat(np.arange(len(test_rows)), 5)):
            raise ValueError("Test ranks do not follow screen/caption blocks")
        ranks = {method: archive[stored].copy() for method, stored in [("bm25", "bm25"), ("l14_pad", "l14_pad"), ("rrf", "hybrid"), ("weighted", "weighted")]}
    bootstrap = bootstrap_metrics(ranks, len(test_rows), config["phase3_evaluation"]["bootstrap_samples"], config["seed"])
    bootstrap["source_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    write_json(output / "bootstrap_ci.json", bootstrap)
    clusters_path = output / "clusters.json"
    clusters = json.loads(clusters_path.read_text(encoding="utf-8"))
    for cluster in clusters["clusters"]:
        if cluster["cluster_id"] == 1:
            cluster["name"] = "Chào mừng / giới thiệu ứng dụng"
    write_json(clusters_path, clusters)
    cluster_report = config["paths"]["cluster_report"]
    cluster_report.write_text(cluster_report.read_text(encoding="utf-8").replace("Chào mừng và đăng nhập", "Chào mừng / giới thiệu ứng dụng"), encoding="utf-8")
    lines = ["## Bổ sung Phase 3", "", "### Image → Image cùng ứng dụng", "",
             f"{same_app['queries']:,} truy vấn hợp lệ, {same_app['eligible_apps']} app có ≥2 màn hình test. Gallery mỗi truy vấn có {same_app['gallery_per_query']:,} ảnh test, loại chính truy vấn. Liên quan khi cùng app_package.",
             "P@k lấy số ảnh liên quan chia k; AP@10 lấy tổng precision tại hạng liên quan chia min(số ảnh liên quan trong gallery, 10). Baseline ngẫu nhiên là kỳ vọng giải tích của hoán vị không hoàn lại, không có self-match.", "",
             markdown_table(["Phương pháp", "P@5", "P@10", "mAP@10"], [[method, *[f"{values[metric]:.6f}" for metric in ("P@5", "P@10", "mAP@10")]] for method, values in same_app["metrics"].items()]), "",
             "Đây là giao thức ảnh chụp → ảnh chụp cùng app, khác semantic → screenshot. Kết quả semantic âm tính ở phần Phase 2 và results.json được giữ nguyên, không thay thế bằng bảng này.", "",
             "### Bootstrap ghép cặp theo màn hình", "",
             f"Resample {len(test_rows):,} màn hình test kèm đủ năm caption/màn hình; {bootstrap['iterations']:,} lần, seed 42, CI percentile 95%. Cùng các mẫu bootstrap cho mọi phương pháp và hiệu. Không chọn lại model/alpha trên test.", "",
             markdown_table(["Phương pháp", "R@10 [CI 95%]", "MRR [CI 95%]"], [[method, *[f"{values[metric]['estimate']:.6f} [{values[metric]['low']:.6f}, {values[metric]['high']:.6f}]" for metric in ("R@10", "MRR")]] for method, values in bootstrap["methods"].items()]), "",
             markdown_table(["Hiệu ghép cặp", "Δ R@10 [CI 95%]", "Δ MRR [CI 95%]"], [[method, *[f"{values[metric]['estimate']:.6f} [{values[metric]['low']:.6f}, {values[metric]['high']:.6f}]" for metric in ("R@10", "MRR")]] for method, values in bootstrap["differences"].items()]), ""]
    for method, values in bootstrap["differences"].items():
        conclusions = [f"{metric}: {'CI không chứa 0, cải thiện có ý nghĩa theo giao thức bootstrap này' if interval['low'] > 0 else 'CI chứa hoặc cắt 0, chưa đủ bằng chứng cải thiện'}" for metric, interval in values.items()]
        lines.append(f"- {method}: " + "; ".join(conclusions) + ".")
    lines.extend(["", "Giới hạn: giả định các màn hình là block độc lập; các màn hình cùng app có thể tương quan. Chưa bootstrap theo app và không hiệu chỉnh kiểm định nhiều so sánh.",
                  "Tên cụm 1 được đổi thành **Chào mừng / giới thiệu ứng dụng**; không chạy lại K-means hoặc sửa cluster_id.",
                  "Trong JSON Phase 2, khóa hybrid vẫn có nghĩa RRF; từ Phase 3, mode hybrid của ứng dụng là weighted, mode rrf là RRF. Các số liệu Phase 2 không đổi.", ""])
    report = config["paths"]["eval_report"]
    original = report.read_text(encoding="utf-8").split("## Bổ sung Phase 3")[0].rstrip()
    report.write_text(original + "\n\n" + "\n".join(lines), encoding="utf-8")
    return {"same_app": same_app, "bootstrap": bootstrap}
