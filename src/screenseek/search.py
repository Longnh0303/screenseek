"""API tìm kiếm dùng chung cho CLI và Phase 3, hỗ trợ fusion và bộ lọc."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from screenseek.artifacts import read_screens
from screenseek.config import load_config
from screenseek.embed import ClipEncoder
from screenseek.index import load_index
from screenseek.lexical import load_lexical


def rrf(rankings: list[list[tuple[int, float]]], k: int = 60) -> list[tuple[int, float]]:
    """Cộng nghịch đảo hạng bắt đầu từ 1; hòa điểm theo ID tăng dần."""
    if k <= 0:
        raise ValueError("RRF k must be positive")
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, (screen_id, _) in enumerate(ranking, 1):
            scores[screen_id] = scores.get(screen_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def normalized_scores(ranking: list[tuple[int, float]]) -> dict[int, float]:
    """Min-max trong danh sách ứng viên; dãy hằng được quy về 0."""
    if not ranking:
        return {}
    minimum = min(score for _, score in ranking)
    maximum = max(score for _, score in ranking)
    return {screen_id: (score - minimum) / (maximum - minimum) if maximum > minimum else 0.0 for screen_id, score in ranking}


def weighted_fusion(bm25: list[tuple[int, float]], clip: list[tuple[int, float]], alpha: float) -> list[tuple[int, float]]:
    """Fusion điểm chuẩn hóa, ứng viên vắng ở một nhánh nhận điểm 0."""
    if not 0 <= alpha <= 1:
        raise ValueError("alpha must be between 0 and 1")
    lexical = normalized_scores(bm25)
    visual = normalized_scores(clip)
    scores = {screen_id: alpha * visual.get(screen_id, 0.0) + (1 - alpha) * lexical.get(screen_id, 0.0) for screen_id in lexical.keys() | visual.keys()}
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


class SearchEngine:
    """Nạp metadata một lần, cache model và chỉ mục theo gallery khi cần."""

    def __init__(self, config: dict[str, Any] | Path | None = None) -> None:
        """Dùng model tốt nhất trên val nếu đã có kết quả đánh giá."""
        if not isinstance(config, dict):
            config = load_config(config or Path(__file__).resolve().parents[2] / "configs/config.yaml")
        self.config = config
        self.rows = read_screens(config)
        self.metadata = {row["screen_id"]: row for row in self.rows}
        selection_path = config["paths"]["evaluation"] / "selection.json"
        selection = json.loads(selection_path.read_text(encoding="utf-8")) if selection_path.exists() else {}
        self.model_name = config["search"].get("default_model", selection.get("best_clip", "l14_pad"))
        self.alpha = config["search"].get("default_alpha", selection.get("alpha", 0.6))
        self.encoders: dict[str, ClipEncoder] = {}
        self.vector_indexes: dict[tuple[str, str], Any] = {}
        self.lexical_indexes: dict[str, Any] = {}
        clusters_path = config["paths"]["evaluation"] / "clusters.json"
        clusters = json.loads(clusters_path.read_text(encoding="utf-8")) if clusters_path.exists() else {}
        self.cluster_names = {item["cluster_id"]: item["name"] for item in clusters.get("clusters", [])}

    def warmup(self) -> None:
        """Nạp model/chỉ mục gallery all và chạy cả hai đường truy vấn."""
        self.search_text("login screen", k=1)
        with Image.open(self.config["paths"]["project_root"] / self.rows[0]["image_path"]) as image:
            self.search_image(image, k=1)

    def _validate(self, k: int, gallery: str) -> None:
        """Từ chối gallery ngoài giao thức và số kết quả không dương."""
        if gallery not in ("all", "test"):
            raise ValueError("gallery must be all or test")
        if k <= 0:
            raise ValueError("k must be positive")

    def _encoder(self, name: str) -> ClipEncoder:
        """Cache encoder theo model và biến thể ảnh."""
        if name not in self.encoders:
            tag, variant = name.split("_")
            self.encoders[name] = ClipEncoder(self.config, tag, variant)
        return self.encoders[name]

    def _clip(self, vector: np.ndarray, name: str, gallery: str, count: int) -> list[tuple[int, float]]:
        """Tra FlatIP và bảo toàn ánh xạ ID của gallery."""
        key = (name, gallery)
        if key not in self.vector_indexes:
            self.vector_indexes[key] = load_index(self.config, name, gallery)
        scores, ids = self.vector_indexes[key].search(vector[None], count)
        return sorted([(int(screen_id), float(score)) for screen_id, score in zip(ids[0], scores[0])], key=lambda item: (-item[1], item[0]))

    def _bm25(self, query: str, gallery: str, count: int) -> list[tuple[int, float]]:
        """Chỉ dùng tài liệu của gallery để xây thống kê BM25."""
        if gallery not in self.lexical_indexes:
            rows = [row for row in self.rows if gallery == "all" or row["split"] == gallery]
            self.lexical_indexes[gallery] = load_lexical(self.config, rows, gallery)
        return self.lexical_indexes[gallery].search(query, count)

    def _results(self, ranking: list[tuple[int, float]], bm25: list[tuple[int, float]], clip: list[tuple[int, float]], k: int, category: str | None, app: str | None) -> list[dict[str, Any]]:
        """Lọc sau truy hồi lấy dư; trả đủ metadata và hạng mỗi nhánh."""
        lexical_ranks = {screen_id: rank for rank, (screen_id, _) in enumerate(bm25, 1)}
        clip_ranks = {screen_id: rank for rank, (screen_id, _) in enumerate(clip, 1)}
        lexical_scores = dict(bm25)
        clip_scores = dict(clip)
        output = []
        for screen_id, score in ranking:
            row = self.metadata[screen_id]
            if category is not None and row["category"] != category:
                continue
            if app is not None and app not in (row["app_package"], row["play_store_name"]):
                continue
            output.append({"screen_id": screen_id, "score": score, "rank": len(output) + 1,
                           "rank_bm25": lexical_ranks.get(screen_id), "rank_clip": clip_ranks.get(screen_id),
                           "score_bm25": lexical_scores.get(screen_id), "score_clip": clip_scores.get(screen_id),
                           "cluster_id": row.get("cluster_id"),
                           "cluster_name": getattr(self, "cluster_names", {}).get(row.get("cluster_id"), "Chưa phân cụm"),
                           "caption_main": row["caption_main"], "app": row["app_package"],
                           "category": row["category"], "image_path": str(self.config["paths"]["project_root"] / row["image_path"])})
            if len(output) == k:
                break
        return output

    def search_text(self, query: str, k: int = 10, mode: str = "hybrid", gallery: str = "all", category: str | None = None, app: str | None = None) -> list[dict[str, Any]]:
        """Tìm văn bản; hybrid dùng weighted đã chọn trên val, rrf tách riêng."""
        self._validate(k, gallery)
        if mode not in ("hybrid", "rrf", "bm25", "clip", "weighted"):
            raise ValueError("Unsupported text search mode")
        count = max(k, self.config["search"]["filter_candidates"] if category is not None or app is not None else self.config["search"]["candidates"])
        bm25 = self._bm25(query, gallery, count) if mode != "clip" else []
        clip = self._clip(self._encoder(self.model_name).encode_text([query])[0], self.model_name, gallery, count) if mode != "bm25" else []
        if mode == "rrf":
            ranking = rrf([bm25, clip], self.config["search"]["rrf_k"])
        elif mode in ("hybrid", "weighted"):
            ranking = weighted_fusion(bm25, clip, self.alpha)
        else:
            ranking = bm25 if mode == "bm25" else clip
        return self._results(ranking, bm25, clip, k, category, app)

    def search_image(self, image: Image.Image | str | Path, k: int = 10, mode: str = "clip", gallery: str = "all", category: str | None = None, app: str | None = None) -> list[dict[str, Any]]:
        """Truy vấn ảnh bằng CLIP; không tự sinh OCR hay văn bản cho BM25."""
        self._validate(k, gallery)
        if mode != "clip":
            raise ValueError("Image-only queries support clip mode, not lexical fusion")
        count = max(k, self.config["search"]["filter_candidates"] if category is not None or app is not None else self.config["search"]["candidates"])
        if isinstance(image, (str, Path)):
            with Image.open(image) as opened:
                vector = self._encoder(self.model_name).encode_image(opened)
        else:
            vector = self._encoder(self.model_name).encode_image(image)
        clip = self._clip(vector, self.model_name, gallery, count)
        return self._results(clip, [], clip, k, category, app)


@lru_cache(maxsize=1)
def get_engine(config_path: Path | None = None) -> SearchEngine:
    """Dùng chung một SearchEngine đã warm-up trong mỗi tiến trình ứng dụng."""
    engine = SearchEngine(config_path)
    engine.warmup()
    return engine
