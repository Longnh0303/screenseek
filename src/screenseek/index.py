"""Chỉ mục FAISS inner product và benchmark HNSW so với Flat chính xác."""

import json
import logging
from pathlib import Path
import time
from typing import Any

import faiss
import numpy as np

from screenseek.artifacts import fingerprint, read_screens, write_json

LOGGER = logging.getLogger(__name__)


class VectorIndex:
    """Ánh xạ kết quả FAISS về screen_id theo đúng thứ tự embedding."""

    def __init__(self, index: Any, ids: np.ndarray) -> None:
        """Kiểm tra số lượng ID trước khi phục vụ truy vấn."""
        if index.ntotal != len(ids):
            raise ValueError("Index and ID count mismatch")
        self.index = index
        self.ids = ids

    def search(self, vectors: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        """Trả điểm và ID, giới hạn k theo số vector thực."""
        scores, positions = self.index.search(np.ascontiguousarray(vectors, dtype=np.float32), min(k, len(self.ids)))
        return scores, self.ids[positions]


def build_indexes(config: dict[str, Any]) -> dict[str, Any]:
    """Tạo Flat cho từng bộ embedding và từng gallery, bỏ qua cache hợp lệ."""
    faiss.omp_set_num_threads(config["index"]["threads"])
    rows = read_screens(config)
    split_by_id = {row["screen_id"]: row["split"] for row in rows}
    directory = config["paths"]["indexes"]
    directory.mkdir(parents=True, exist_ok=True)
    summary = {}
    for path in sorted(config["paths"]["embeddings"].glob("*.npy")):
        if path.stem.endswith("_ids") or path.stem.startswith("text_"):
            continue
        metadata_path = path.with_suffix(".json")
        if not metadata_path.exists():
            continue
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        vectors = np.load(path, mmap_mode="r")
        ids = np.load(path.with_name(path.stem + "_ids.npy"))
        for gallery in ("all", "val", "test"):
            mask = np.ones(len(ids), dtype=bool) if gallery == "all" else np.array([split_by_id[int(screen_id)] == gallery for screen_id in ids])
            selected_ids = ids[mask]
            stem = f"{path.stem}_{gallery}"
            index_path = directory / f"{stem}.index"
            signature = fingerprint([metadata["signature"], gallery, selected_ids.tolist()])
            manifest_path = directory / f"{stem}.json"
            if index_path.exists() and manifest_path.exists() and json.loads(manifest_path.read_text())["signature"] == signature:
                LOGGER.info("Index cache hit: %s", stem)
            else:
                index = faiss.IndexFlatIP(vectors.shape[1])
                index.add(np.ascontiguousarray(vectors[mask], dtype=np.float32))
                faiss.write_index(index, str(index_path))
                np.save(directory / f"{stem}_ids.npy", selected_ids)
                write_json(manifest_path, {"signature": signature, "rows": len(selected_ids)})
            summary[stem] = {"bytes": index_path.stat().st_size, "rows": len(selected_ids)}
    write_json(directory / "summary.json", summary)
    return summary


def load_index(config: dict[str, Any], name: str, gallery: str) -> VectorIndex:
    """Nạp chỉ mục và ID đã lưu mà không encode lại ảnh."""
    faiss.omp_set_num_threads(config["index"]["threads"])
    stem = config["paths"]["indexes"] / f"{name}_{gallery}"
    return VectorIndex(faiss.read_index(str(stem) + ".index"), np.load(str(stem) + "_ids.npy"))


def benchmark_indexes(config: dict[str, Any]) -> dict[str, Any]:
    """Đo truy vấn đơn lẻ trên test với cùng vector semantic và số thread."""
    flat = load_index(config, "b32_pad", "test")
    ids = np.load(config["paths"]["embeddings"] / "b32_pad_semantic_ids.npy")
    vectors = np.load(config["paths"]["embeddings"] / "b32_pad_semantic.npy", mmap_mode="r")
    positions = {int(screen_id): offset for offset, screen_id in enumerate(ids)}
    gallery = np.load(config["paths"]["embeddings"] / "b32_pad.npy", mmap_mode="r")
    image_ids = np.load(config["paths"]["embeddings"] / "b32_pad_ids.npy")
    image_positions = {int(screen_id): offset for offset, screen_id in enumerate(image_ids)}
    gallery_vectors = np.ascontiguousarray(gallery[[image_positions[int(screen_id)] for screen_id in flat.ids]])
    settings = config["index"]
    rng = np.random.default_rng(config["seed"])
    sampled = rng.choice(flat.ids, min(settings["benchmark_queries"], len(flat.ids)), replace=False)
    queries = np.ascontiguousarray(vectors[[positions[int(screen_id)] for screen_id in sampled]])
    approximate = faiss.IndexHNSWFlat(gallery_vectors.shape[1], settings["hnsw_m"], faiss.METRIC_INNER_PRODUCT)
    approximate.hnsw.efConstruction = settings["ef_construction"]
    approximate.hnsw.rng = faiss.RandomGenerator(config["seed"])
    approximate.add(gallery_vectors)
    approximate.hnsw.efSearch = settings["ef_search"]
    path = config["paths"]["indexes"] / "b32_pad_test_hnsw.index"
    faiss.write_index(approximate, str(path))
    _, exact_neighbors = flat.index.search(queries, 10)
    _, approximate_neighbors = approximate.search(queries, 10)
    overlap = float(np.mean([len(set(exact) & set(approx)) / 10 for exact, approx in zip(exact_neighbors, approximate_neighbors)]))
    result = {"queries": len(queries), "threads": settings["threads"], "query_source": "test semantic images", "settings": settings, "methods": {}}
    for name, index, recall in (("Flat", flat.index, 1.0), ("HNSW", approximate, overlap)):
        index.search(queries[:10], 10)
        durations = []
        for _ in range(settings["benchmark_repeats"]):
            started = time.perf_counter()
            for query in queries:
                index.search(query[None], 10)
            durations.append((time.perf_counter() - started) * 1000 / len(queries))
        result["methods"][name] = {"recall@10": recall, "ms_per_query": float(np.mean(durations)), "MB": len(faiss.serialize_index(index)) / 1e6}
    write_json(config["paths"]["evaluation"] / "index_benchmark.json", result)
    return result
