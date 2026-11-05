"""Kiểm tra offline toàn trình thu nhỏ, tính idempotent, kích thước ảnh và STOP."""

from io import BytesIO
import json
from typing import Any

from datasets import Dataset, DatasetDict
from PIL import Image
import pytest

from screenseek.data import DatasetStopError, build_dataset, prepare_screen
from screenseek.db import ScreenDatabase
from screenseek.stats import write_statistics


def encoded_image(mode: str, size: tuple[int, int]) -> dict[str, Any]:
    """Tạo ảnh mã hóa nhỏ để kiểm tra hành vi thực của Pillow và datasets."""
    output = BytesIO()
    with Image.new(mode, size) as image:
        image.save(output, format="PNG")
    return {"bytes": output.getvalue(), "path": None}


def inspection_evidence(config: dict[str, Any], status: str = "PASS") -> None:
    """Ghi bằng chứng kiểm tra biệt lập khớp revision dataset trong cấu hình."""
    path = config["paths"]["inspection_evidence"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "status": status, "requested_dataset": config["dataset"]["name"],
        "resolved_dataset": "bevaya/RICO-Screen2Words",
        "revision": config["dataset"]["revision"],
        "splits": {split: {} for split in config["dataset"]["splits"]},
    }), encoding="utf-8")


def test_offline_build_and_idempotence(
    isolated_config: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Tạo bản ghi mọi split hai lần và kiểm tra DB, ảnh, thống kê cùng biểu đồ."""
    config = isolated_config
    inspection_evidence(config)
    splits = DatasetDict()
    for split, screen_id in (("train", 2), ("val", 23), ("test", 126)):
        raw = (config["paths"]["parser_fixtures"] / f"{split}_{screen_id}.json").read_text(encoding="utf-8")
        splits[split] = Dataset.from_list([{
            "screenId": screen_id, "captions": ["a sample screen"] * 5,
            "app_package_name": f"org.example.{split}", "view_hierarchy": raw,
            "image": encoded_image("RGBA", (40, 80)),
            "image_semantic": encoded_image("RGBA", (60, 120)),
        }])
    monkeypatch.setattr("datasets.load_dataset", lambda *args, **kwargs: splits)
    first = build_dataset(config)
    assert first["dataset_rows"] == first["db_rows"] == 3
    assert first["rows_per_split"] == {"train": 1, "val": 1, "test": 1}
    assert first["parser_warnings"] == 0
    assert first["images_saved"] == first["semantic_saved"] == 3
    image_paths = [*config["paths"]["images"].iterdir(), *config["paths"]["images_semantic"].iterdir()]
    mtimes = {path: path.stat().st_mtime_ns for path in image_paths}
    second = build_dataset(config)
    assert second["db_rows"] == 3
    assert second["images_saved"] == second["semantic_saved"] == 0
    assert second["images_skipped"] == second["semantic_skipped"] == 3
    assert {path: path.stat().st_mtime_ns for path in image_paths} == mtimes
    with ScreenDatabase(config["paths"]["database"]) as database:
        row = database.get_screen(2)
        assert (row["width"], row["height"]) == (32, 64)
        assert row["caption_main"] == "a sample screen"
        assert len(json.loads(row["captions_json"])) == 5
        with Image.open(config["paths"]["project_root"] / row["image_path"]) as image:
            assert image.size == (32, 64)
            assert image.mode == "RGB"
        with Image.open(config["paths"]["project_root"] / row["semantic_image_path"]) as image:
            assert image.size == (60, 120)
            assert image.mode == "RGBA"
    from matplotlib import pyplot as plt
    from matplotlib.figure import Figure

    plt.switch_backend("Agg")

    figure_labels: list[tuple[str, str, str]] = []
    original_savefig = Figure.savefig

    def capture_figure(figure: Figure, filename: Any, **kwargs: Any) -> None:
        """Ghi nhận nhãn thực tế trước khi lưu ảnh để phát hiện hồi quy ngôn ngữ."""
        axes = figure.axes[0]
        figure_labels.append((axes.get_title(), axes.get_xlabel(), axes.get_ylabel()))
        original_savefig(figure, filename, **kwargs)

    monkeypatch.setattr(Figure, "savefig", capture_figure)
    report = write_statistics(config, second)
    assert figure_labels == [
        ("Phân bố độ dài caption (tất cả caption)", "Độ dài caption (từ)", "Số lượng"),
        ("Phân bố độ dài UI text hiển thị", "Độ dài UI text (ký tự)", "Số lượng"),
        ("Phân bố component Android hiển thị", "Số node hiển thị", "Loại component"),
    ]
    assert "**3.00 từ**" in report
    assert config["paths"]["stats_report"].read_text(encoding="utf-8") == report
    for name in ("caption_length_hist.png", "component_distribution.png", "ui_text_length_hist.png"):
        with Image.open(config["paths"]["figures"] / name) as figure:
            assert figure.format == "PNG"
            assert all(abs(dpi - config["figures"]["dpi"]) < 1 for dpi in figure.info["dpi"])


@pytest.mark.parametrize("status", [None, "STOP"])
def test_build_requires_passing_inspection(isolated_config: dict[str, Any], status: str | None) -> None:
    """Không tạo database nếu chưa kiểm tra hoặc đã có kết quả STOP."""
    if status is not None:
        inspection_evidence(isolated_config, status)
    with pytest.raises(DatasetStopError):
        build_dataset(isolated_config)
    assert not isolated_config["paths"]["database"].exists()


@pytest.mark.parametrize("hierarchy", [None, "", " ", "{}", "{ }", "[]", "null", '""'])
def test_empty_hierarchy_stops_before_images(
    isolated_config: dict[str, Any], hierarchy: Any,
) -> None:
    """Không tự tạo phương án thay thế khi bản ghi thiếu view hierarchy."""
    with pytest.raises(DatasetStopError, match="STOP"):
        prepare_screen({"screenId": 7, "view_hierarchy": hierarchy}, "train", isolated_config)
    assert not isolated_config["paths"]["images"].exists()


@pytest.mark.parametrize("malformed", [False, True])
def test_optional_semantic_and_malformed_json(
    isolated_config: dict[str, Any], malformed: bool,
) -> None:
    """Xử lý an toàn khi thiếu ảnh semantic tùy chọn hoặc JSON không rỗng bị lỗi."""
    config = isolated_config
    config["paths"]["images"].mkdir(parents=True)
    raw = "{broken" if malformed else (
        config["paths"]["parser_fixtures"] / "train_2.json"
    ).read_text(encoding="utf-8")
    prepared = prepare_screen({
        "screenId": 2, "view_hierarchy": raw, "captions": ["first", "second"],
        "app_package_name": "org.example", "image": encoded_image("RGB", (80, 40)),
    }, "train", config)
    assert prepared.record.semantic_image_path is None
    assert prepared.semantic_saved == prepared.semantic_skipped == 0
    assert (prepared.record.width, prepared.record.height) == (64, 32)
    assert prepared.parser_warnings == int(malformed)
    if malformed:
        assert prepared.record.ui_text == ""
        assert prepared.record.components_json == "{}"


def test_vietnamese_figure_font(config: dict[str, Any]) -> None:
    """Kiểm tra font đã cấu hình có đầy đủ glyph tiếng Việt cần cho biểu đồ."""
    from matplotlib.font_manager import FontProperties, findfont
    from matplotlib.ft2font import FT2Font

    assert config["figures"]["font_family"] == "DejaVu Sans"
    font_path = findfont(FontProperties(family=config["figures"]["font_family"]), fallback_to_default=False)
    characters = set(
        "Phân bố độ dài caption (tất cả caption) Độ dài caption (từ) Số lượng "
        "Phân bố độ dài UI text hiển thị Độ dài UI text (ký tự) "
        "Phân bố component Android hiển thị Số node hiển thị Loại component"
    )
    assert characters <= {chr(codepoint) for codepoint in FT2Font(font_path).get_charmap()}
