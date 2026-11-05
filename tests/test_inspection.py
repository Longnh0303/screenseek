"""Kiểm tra rằng view hierarchy thiếu hoặc rỗng kích hoạt điều kiện dừng."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest


@pytest.fixture
def inspector() -> Any:
    """Nạp module CLI có tên đánh số mà không gọi điểm vào chương trình."""
    path = Path(__file__).resolve().parents[1] / "scripts" / "01_inspect_dataset.py"
    spec = importlib.util.spec_from_file_location("inspect_dataset", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("hierarchy", [None, "", "{}", "[]", "null"])
def test_empty_hierarchy_description(inspector: Any, hierarchy: Any) -> None:
    """Xem container JSON rỗng, null và chuỗi rỗng là dữ liệu rỗng."""
    assert inspector.hierarchy_details(hierarchy)["status"] == "empty"


@pytest.mark.parametrize(
    ("field_present", "raw_hierarchy", "expected_status"),
    [(False, None, "STOP"), (True, "", "STOP"), (True, "{broken", "PASS")],
)
def test_streaming_stop_and_report(
    inspector: Any, isolated_config: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch, field_present: bool,
    raw_hierarchy: Any, expected_status: str,
) -> None:
    """Stream mọi split và lưu nguyên nhân STOP thực tế vào báo cáo."""
    row = {"screenId": 1, "captions": ["sample"]}
    if field_present:
        row["view_hierarchy"] = raw_hierarchy

    class FakeDataset:
        """Cung cấp đúng metadata streaming và API take dùng trong bước kiểm tra."""

        features = None
        info = SimpleNamespace(splits={})

        def take(self, count: int) -> list[dict[str, Any]]:
            """Trả về bản ghi quan sát trong giới hạn yêu cầu."""
            return [row][:count]

    monkeypatch.setattr("datasets.load_dataset", lambda *args, **kwargs: FakeDataset())
    monkeypatch.setattr("huggingface_hub.HfApi", lambda: SimpleNamespace(
        dataset_info=lambda *args, **kwargs: SimpleNamespace(
            id="bevaya/RICO-Screen2Words", sha=isolated_config["dataset"]["revision"],
        ),
    ))
    evidence = inspector.inspect(isolated_config)
    assert evidence["status"] == expected_status
    assert len(evidence["stop_reasons"]) == (3 if expected_status == "STOP" else 0)
    inspector.write_findings(isolated_config, evidence)
    report = isolated_config["paths"]["inspection_report"].read_text(encoding="utf-8")
    if expected_status == "STOP":
        assert "Điều kiện STOP bắt buộc" in report
        assert "missing" in report if not field_present else "empty" in report
    else:
        assert "Điều kiện STOP bắt buộc" not in report
        assert "malformed" in report
