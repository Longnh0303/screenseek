"""Kiểm thử truy hồi bằng ví dụ tay, không tải model hoặc dataset."""

from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
from PIL import Image
import pytest

from screenseek.artifacts import write_json
from screenseek.db import ScreenDatabase
from screenseek.embed import build_embeddings, embedding_signature, pad_square
from screenseek.evaluation import fusion_ranks, query_data
from screenseek.index import build_indexes, load_index
from screenseek.lexical import LexicalIndex, load_lexical, tokenize
from screenseek.metrics import retrieval_metrics, target_ranks
from screenseek.search import SearchEngine, normalized_scores, rrf, weighted_fusion
from test_db import sample_record


def test_rrf_hand_calculation() -> None:
    """Đối chiếu tổng nghịch đảo hạng bắt đầu từ một."""
    result = rrf([[(1, 20), (2, 10)], [(2, 50), (3, 40)]], k=60)
    assert [screen_id for screen_id, _ in result] == [2, 1, 3]
    assert result[0][1] == pytest.approx(1 / 62 + 1 / 61)
    assert result[1][1] == pytest.approx(1 / 61)
    assert result[2][1] == pytest.approx(1 / 62)
    assert rrf([[(2, 0)], [(1, 0)]])[0][0] == 1
    with pytest.raises(ValueError):
        rrf([], 0)


def test_weighted_fusion_hand_calculation() -> None:
    """Kiểm tra min-max từng nhánh, ứng viên vắng và các biên alpha."""
    bm25 = [(1, 8), (2, 4), (3, 0)]
    clip = [(2, 0.9), (4, 0.6), (3, 0.3)]
    scores = dict(weighted_fusion(bm25, clip, 0.6))
    assert scores == pytest.approx({1: 0.4, 2: 0.8, 3: 0, 4: 0.3})
    assert weighted_fusion(bm25, clip, 0)[0][0] == 1
    assert weighted_fusion(bm25, clip, 1)[0][0] == 2
    assert normalized_scores([(1, 2), (2, 2)]) == {1: 0, 2: 0}
    assert weighted_fusion([], [], 0.5) == []
    with pytest.raises(ValueError):
        weighted_fusion([], [], 1.1)


def test_tokenizer_and_no_caption_leakage() -> None:
    """Token hóa đúng regex và không lập chỉ mục caption hay package."""
    assert tokenize("The LOGIN with Google, A x 7 42 café foo_bar!") == ["login", "google", "42", "caf", "foo", "bar"]
    rows = [{"screen_id": 1, "ui_text": "Google login login", "play_store_name": "Mail", "caption_main": "secretcaption", "app_package": "secretpackage"},
            {"screen_id": 2, "ui_text": "Buy cart", "play_store_name": "Shop"},
            {"screen_id": 3, "ui_text": "settings", "play_store_name": "System"}]
    index = LexicalIndex(rows)
    assert "secretcaption" not in index.vocabulary
    assert "secretpackage" not in index.vocabulary
    np.testing.assert_allclose(index.scores(["Google login login"])[0], index.bm25.get_scores(tokenize("Google login login")))
    assert index.search("google", 1)[0][0] == 1
    assert LexicalIndex([{"screen_id": 1, "ui_text": "", "play_store_name": ""}]).scores(["query"]).tolist() == [[0]]


def test_metrics_hand_calculation() -> None:
    """Đối chiếu Recall, MRR, trung vị và hạng hòa điểm."""
    result = retrieval_metrics([1, 2, 5, 10])
    assert result["R@1"] == 0.25
    assert result["R@5"] == 0.75
    assert result["R@10"] == 1
    assert result["MRR"] == pytest.approx(0.45)
    assert result["MedR"] == 3.5
    assert retrieval_metrics([1, 0], gallery_size=10)["MRR"] == 0.5
    assert retrieval_metrics([0])["MedR"] is None
    np.testing.assert_array_equal(target_ranks(np.array([[0.8, 0.8, 0.1], [0, 0, 0]]), np.array([1, 2])), [2, 3])
    with pytest.raises(ValueError):
        retrieval_metrics([])


def test_queries_use_all_five_captions_without_deduplication() -> None:
    """Giữ cả caption trùng và đúng thứ tự đáp án cho mọi màn hình."""
    rows = [{"screen_id": 10, "captions_json": json.dumps(["same"] * 5)},
            {"screen_id": 20, "captions_json": json.dumps(["other"] * 5)}]
    texts, targets = query_data(rows)
    assert texts == ["same"] * 5 + ["other"] * 5
    assert targets.tolist() == [0] * 5 + [1] * 5
    with pytest.raises(ValueError, match="five captions"):
        query_data([{"screen_id": 30, "captions_json": '["only one"]'}])


def test_image_search_filters_and_rejects_lexical_mode(config: dict[str, Any]) -> None:
    """API ảnh dùng CLIP, lấy dư và không tự sinh văn bản cho BM25."""
    engine = SearchEngine.__new__(SearchEngine)
    engine.config = config
    engine.model_name = "b32_pad"
    engine.metadata = {1: {"screen_id": 1, "category": "Tools", "app_package": "tool.app", "play_store_name": "Tool", "caption_main": "settings", "image_path": "one.jpg"}}
    engine._encoder = lambda name: SimpleNamespace(encode_image=lambda image: np.ones(4))
    calls = []
    def visual(vector: np.ndarray, name: str, gallery: str, count: int) -> list[tuple[int, float]]:
        """Ghi nhận gallery và số lượng ứng viên của truy vấn ảnh."""
        calls.append((gallery, count))
        return [(1, 0.9)]
    engine._clip = visual
    result = engine.search_image(Image.new("RGB", (10, 20)), gallery="test", category="Tools", app="tool.app")
    assert calls == [("test", 500)]
    assert result[0]["rank_clip"] == 1 and result[0]["rank_bm25"] is None
    with pytest.raises(ValueError, match="Image-only"):
        engine.search_image(Image.new("RGB", (10, 20)), mode="bm25")


def test_fusion_full_gallery_zero_extension(config: dict[str, Any]) -> None:
    """Ngoài top-100 nhận điểm 0 nhưng vẫn có hạng đầy đủ theo ID."""
    lexical = {"positions": np.array([[3, 1], [1, 3]]), "scores": np.array([[5, 0], [0, 0]])}
    visual = {"positions": np.array([[1, 3], [3, 1]]), "scores": np.array([[5, 0], [0, 0]])}
    np.testing.assert_array_equal(fusion_ranks(config, lexical, visual, np.array([0, 4])), [3, 5])
    np.testing.assert_array_equal(fusion_ranks(config, lexical, visual, np.array([0, 4]), 0.5), [3, 5])


def test_application_hybrid_is_weighted_and_rrf_is_explicit(config: dict[str, Any]) -> None:
    """Tên mode Phase 3 thay đổi nhưng hàm RRF và số liệu Phase 2 giữ nguyên."""
    engine = SearchEngine.__new__(SearchEngine)
    engine.config = config
    engine.model_name = "l14_pad"
    engine.alpha = 0.6
    engine.metadata = {screen_id: {"screen_id": screen_id, "category": "Tools", "app_package": "app", "play_store_name": "App", "caption_main": "UI", "image_path": "image.jpg"} for screen_id in (1, 2, 3)}
    engine._bm25 = lambda *args: [(1, 100), (2, 1), (3, 0)]
    engine._clip = lambda *args: [(3, 100), (2, 99), (1, 0)]
    engine._encoder = lambda name: SimpleNamespace(encode_text=lambda texts: np.zeros((1, 4)))
    assert engine.search_text("UI", mode="hybrid") == engine.search_text("UI", mode="weighted")
    assert engine.search_text("UI", mode="hybrid")[0]["screen_id"] == 3
    assert engine.search_text("UI", mode="rrf")[0]["screen_id"] == 1


def test_application_engine_is_warmed_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """Factory ứng dụng chỉ tạo và warm-up engine một lần cho cùng cấu hình."""
    from screenseek import search
    calls = []
    instance = SimpleNamespace(warmup=lambda: calls.append("warmup"))
    monkeypatch.setattr(search, "SearchEngine", lambda config: calls.append("init") or instance)
    search.get_engine.cache_clear()
    try:
        assert search.get_engine() is search.get_engine()
        assert calls == ["init", "warmup"]
    finally:
        search.get_engine.cache_clear()


@pytest.mark.parametrize("mode", ["hybrid", "rrf", "weighted", "bm25", "clip"])
def test_search_filters_and_oversampling(config: dict[str, Any], mode: str) -> None:
    """Lấy dư top-500 trước bộ lọc category/app, giữ đủ trường API."""
    engine = SearchEngine.__new__(SearchEngine)
    engine.config = config
    engine.model_name = "b32_pad"
    engine.alpha = 0.5
    engine.metadata = {1: {"screen_id": 1, "category": "Shopping", "app_package": "shop.app", "play_store_name": "Shop", "caption_main": "cart", "image_path": "one.jpg"},
                       2: {"screen_id": 2, "category": "Tools", "app_package": "tool.app", "play_store_name": "Tool", "caption_main": "settings", "image_path": "two.jpg"}}
    calls = []
    def lexical(query: str, gallery: str, count: int) -> list[tuple[int, float]]:
        """Ghi nhận tham số mà không nạp dữ liệu thực."""
        calls.append(("bm25", gallery, count))
        return [(2, 3), (1, 1)]
    def visual(vector: np.ndarray, name: str, gallery: str, count: int) -> list[tuple[int, float]]:
        """Mô phỏng truy hồi ảnh không cần GPU."""
        calls.append(("clip", gallery, count))
        return [(1, 0.9), (2, 0.5)]
    engine._bm25 = lexical
    engine._clip = visual
    engine._encoder = lambda name: SimpleNamespace(encode_text=lambda texts: np.zeros((1, 4)))
    result = engine.search_text("cart", k=5, mode=mode, gallery="test", category="Shopping", app="Shop")
    assert len(result) == 1 and result[0]["screen_id"] == 1
    assert result[0]["rank"] == 1
    assert set(result[0]) == {"screen_id", "score", "rank", "rank_bm25", "rank_clip", "score_bm25", "score_clip", "cluster_id", "cluster_name", "caption_main", "app", "category", "image_path"}
    assert all(gallery == "test" and count == 500 for _, gallery, count in calls)
    assert engine.search_text("cart", mode=mode, category="Missing") == []
    with pytest.raises(ValueError):
        engine.search_text("cart", gallery="train")
    with pytest.raises(ValueError):
        engine.search_text("cart", k=0)


def test_migration_idempotence_and_preserves_clusters(tmp_path: Path) -> None:
    """Migration thêm cột một lần, upsert dữ liệu không xóa cluster_id."""
    path = tmp_path / "old.db"
    with ScreenDatabase(path) as database:
        database.upsert(sample_record(1))
        for column in ("category", "play_store_name", "cluster_id"):
            database.connection.execute(f"ALTER TABLE screens DROP COLUMN {column}")
    for _ in range(2):
        with ScreenDatabase(path) as database:
            assert database.get_screen(1)["cluster_id"] is None
            columns = [row["name"] for row in database.connection.execute("PRAGMA table_info(screens)")]
            assert all(columns.count(name) == 1 for name in ("category", "play_store_name", "cluster_id"))
    with ScreenDatabase(path) as database:
        database.connection.execute("UPDATE screens SET cluster_id=3")
        database.upsert(replace(sample_record(1), category="Tools", play_store_name="Settings"))
        assert database.get_screen(1)["cluster_id"] == 3


def test_pad_preserves_ui_extremes() -> None:
    """Padding giữ cả đầu/cuối giao diện và đúng nền trắng hai bên."""
    image = Image.new("RGB", (10, 30), "red")
    image.putpixel((5, 0), (0, 255, 0))
    image.putpixel((5, 29), (0, 0, 255))
    padded = pad_square(image)
    assert padded.size == (30, 30)
    assert padded.getpixel((0, 0)) == (255, 255, 255)
    assert padded.getpixel((15, 0)) == (0, 255, 0)
    assert padded.getpixel((15, 29)) == (0, 0, 255)


def test_embedding_and_index_cache_without_encoder(isolated_config: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Cache hợp lệ không khởi tạo encoder; index bảo toàn ID qua round-trip."""
    from screenseek import embed
    config = isolated_config
    config["embedding"]["models"] = {"b32": {**config["embedding"]["models"]["b32"], "variants": ["pad"]}}
    root = config["paths"]["project_root"]
    root.mkdir(parents=True, exist_ok=True)
    for name in ("one.jpg", "semantic.png"):
        Image.new("RGB", (10, 20), "white").save(root / name)
    with ScreenDatabase(config["paths"]["database"]) as database:
        database.upsert(replace(sample_record(10, "test"), image_path="one.jpg", semantic_image_path="semantic.png"))
        rows = list(database.iter_split("test"))
    directory = config["paths"]["embeddings"]
    directory.mkdir(parents=True, exist_ok=True)
    for semantic in (False, True):
        name = "b32_pad" + ("_semantic" if semantic else "")
        np.save(directory / f"{name}.npy", np.array([[1, 0, 0]], dtype=np.float32))
        np.save(directory / f"{name}_ids.npy", np.array([10]))
        write_json(directory / f"{name}.json", {"signature": embedding_signature(config, rows, "b32", "pad", semantic), "shape": [1, 3]})
    def forbidden(*args: Any, **kwargs: Any) -> None:
        """Thất bại ngay nếu cache vẫn khiến model bị nạp."""
        raise AssertionError("Encoder should not be constructed on a cache hit")
    monkeypatch.setattr(embed, "ClipEncoder", forbidden)
    assert all(item["cache_hit"] for item in build_embeddings(config).values())
    build_indexes(config)
    paths = list(config["paths"]["indexes"].glob("*.index"))
    modified = {path: path.stat().st_mtime_ns for path in paths}
    build_indexes(config)
    assert modified == {path: path.stat().st_mtime_ns for path in paths}
    scores, ids = load_index(config, "b32_pad", "test").search(np.array([[1, 0, 0]], dtype=np.float32), 10)
    assert ids.tolist() == [[10]] and scores.tolist() == [[1]]
    lexical = load_lexical(config, rows, "test")
    assert load_lexical(config, rows, "test").search("Visible", 10) == lexical.search("Visible", 10)
