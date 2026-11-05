"""Metric truy hồi một đáp án đúng với hỗ trợ kết quả bị cắt ứng viên."""

from typing import Any, Sequence

import numpy as np


def retrieval_metrics(ranks: Sequence[int] | np.ndarray, recall_k: Sequence[int] = (1, 5, 10), gallery_size: int | None = None) -> dict[str, Any]:
    """Hạng bắt đầu từ 1; hạng 0 nghĩa là không được truy hồi, MRR đóng góp 0."""
    values = np.asarray(ranks, dtype=np.int64)
    if values.ndim != 1 or not len(values) or np.any(values < 0):
        raise ValueError("ranks must be a nonempty one-dimensional nonnegative array")
    present = values > 0
    reciprocals = np.zeros(len(values), dtype=np.float64)
    reciprocals[present] = 1.0 / values[present]
    median_values = values.astype(np.float64)
    median_values[~present] = (gallery_size + 1) if gallery_size is not None else np.inf
    median = float(np.median(median_values))
    return {**{f"R@{cutoff}": float(np.mean(present & (values <= cutoff))) for cutoff in recall_k},
            "MRR": float(np.mean(reciprocals)), "MedR": median if np.isfinite(median) else None,
            "queries": len(values), "retrieved": int(present.sum())}


def target_ranks(scores: np.ndarray, targets: np.ndarray) -> np.ndarray:
    """Tính hạng đầy đủ, hòa điểm theo cột tăng dần tương ứng ID đã sắp."""
    relevant = scores[np.arange(len(scores)), targets][:, None]
    columns = np.arange(scores.shape[1])[None]
    return 1 + (scores > relevant).sum(axis=1) + ((scores == relevant) & (columns < targets[:, None])).sum(axis=1)
