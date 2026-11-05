"""Đo latency warm search của gallery all, tách loại truy vấn và mode."""

import argparse
from datetime import datetime
from pathlib import Path
import sys
import time

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.artifacts import markdown_table, write_json
from screenseek.search import get_engine


def main() -> None:
    """Đo 50 truy vấn mỗi mode sau warm-up, lưu cả mẫu thô."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    args = parser.parse_args()
    engine = get_engine(args.config)
    config = engine.config
    rng = np.random.default_rng(config["seed"])
    rows = [row for row in engine.rows if row["split"] == "test"]
    selected = [rows[index] for index in rng.choice(len(rows), config["phase3_evaluation"]["latency_queries"], replace=False)]
    results = []
    for kind, modes in [("text", ["hybrid", "rrf", "bm25", "clip"]), ("image", ["clip"])]:
        for mode in modes:
            samples = []
            for row in selected:
                if torch.cuda.is_available():
                    torch.cuda.synchronize()
                started = time.perf_counter()
                if kind == "text":
                    engine.search_text(row["caption_main"], k=config["app"]["default_k"], mode=mode)
                else:
                    engine.search_image(config["paths"]["project_root"] / row["image_path"], k=config["app"]["default_k"])
                if torch.cuda.is_available():
                    torch.cuda.synchronize()
                samples.append((time.perf_counter() - started) * 1000)
            results.append({"kind": kind, "mode": mode, "queries": len(samples), "p50_ms": float(np.percentile(samples, 50)),
                            "p95_ms": float(np.percentile(samples, 95)), "samples_ms": samples})
    result = {"time": datetime.now().astimezone().isoformat(), "gallery": "all", "screens": len(engine.rows), "model": engine.model_name,
              "alpha": engine.alpha, "seed": config["seed"], "k": config["app"]["default_k"], "device": torch.cuda.get_device_name() if torch.cuda.is_available() else "CPU",
              "query_screen_ids": [row["screen_id"] for row in selected], "results": results}
    write_json(config["paths"]["evaluation"] / "latency.json", result)
    lines = ["# Latency tìm kiếm gallery all", "", f"{len(engine.rows):,} màn hình; CLIP {engine.model_name}; α={engine.alpha}; k={result['k']}; {result['device']}.", "",
             "Mỗi mode có 50 truy vấn test khác nhau, lấy mẫu không hoàn lại với seed 42. Warm-up model, BM25 và FlatIP trước khi bấm giờ; chạy tuần tự, đồng bộ CUDA hai phía.",
             "Text gồm encode, truy hồi, fusion, bổ sung metadata; image gồm mở/giải mã ảnh, tiền xử lý, encode và truy hồi. Không gồm HTTP, render Gradio hoặc API OpenAI.", "",
             markdown_table(["Loại", "Mode", "Truy vấn", "p50 (ms)", "p95 (ms)"], [[item["kind"], item["mode"], item["queries"], f"{item['p50_ms']:.2f}", f"{item['p95_ms']:.2f}"] for item in results]), "",
             f"Thời điểm: {result['time']}. Mẫu thô: `eval/results/latency.json`. Đây là phép đo warm đơn người dùng, không phải tải đồng thời."]
    (config["paths"]["project_root"] / "docs/latency.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
