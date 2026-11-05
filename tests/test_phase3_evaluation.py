"""Đối chiếu đánh giá bổ sung bằng ví dụ tay và kỳ vọng giải tích."""

from itertools import permutations

import numpy as np
import pytest

from screenseek.phase3_evaluation import bootstrap_metrics, random_same_app_baseline, same_app_metrics


def test_same_app_metrics_hand_calculation() -> None:
    """Liên quan ở hạng 1 và 3 cho AP=(1+2/3)/2, không tính self."""
    apps = np.asarray(["same", "same", "other", "same", *["different"] * 7])
    order = np.asarray([[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]])
    result = same_app_metrics(order, np.asarray([0]), apps)
    assert result["P@5"] == pytest.approx(0.4)
    assert result["P@10"] == pytest.approx(0.2)
    assert result["mAP@10"] == pytest.approx((1 + 2 / 3) / 2)


def test_random_analytic_against_all_permutations() -> None:
    """Đối chiếu kỳ vọng AP bằng liệt kê vị trí hai ảnh liên quan trong 10 hạng."""
    values = []
    for first, second in permutations(range(10), 2):
        relevant = np.zeros(10)
        relevant[[first, second]] = 1
        values.append(np.sum(np.cumsum(relevant) / np.arange(1, 11) * relevant) / 2)
    result = random_same_app_baseline(np.asarray([2]), 10)
    assert result["P@5"] == result["P@10"] == pytest.approx(0.2)
    assert result["mAP@10"] == pytest.approx(np.mean(values))


def test_paired_block_bootstrap_is_seeded_and_keeps_queries() -> None:
    """Block có năm caption, hiệu paired bằng 0 khi hai phương pháp giống nhau."""
    ranks = {name: np.asarray([1] * 5 + [20] * 5) for name in ("bm25", "l14_pad", "rrf", "weighted")}
    result = bootstrap_metrics(ranks, 2, iterations=100, seed=42)
    assert result == bootstrap_metrics(ranks, 2, iterations=100, seed=42)
    assert result["methods"]["bm25"]["R@10"]["estimate"] == 0.5
    assert result["methods"]["bm25"]["MRR"]["estimate"] == pytest.approx(0.525)
    assert result["differences"]["weighted_minus_l14_pad"]["R@10"] == {"estimate": 0, "low": 0, "high": 0}
    with pytest.raises(ValueError, match="five positive"):
        bootstrap_metrics({name: np.asarray([1]) for name in ranks}, 2)
