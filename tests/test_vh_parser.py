"""Test hồi quy trên dữ liệu thực và hành vi phòng vệ của parser."""

import json
from typing import Any

import pytest

from screenseek.vh_parser import COMPONENT_TYPES, ViewHierarchyParser, component_type


@pytest.mark.parametrize(
    ("filename", "expected_text", "expected_components"),
    [
        (
            "train_2.json",
            "1990 | Fri, Jun 15 | Previous month | Next month | Done",
            {"Layout": 13, "Other": 1, "TextView": 2, "ImageButton": 2, "Button": 1},
        ),
        (
            "val_23.json",
            "Browser Tips | 1. Long-press back button to exit browser\n\n"
            "2. Swipe from left edge toward the right (---->) to go back\n\n"
            "3. Swipe from right edge toward the left (<----)to go forward\n\n"
            "4. Visit settings and advanced settings to change options\n\n"
            "5. Long-press on the new tab button to open the last closed tab | Ok",
            {"Layout": 10, "Other": 1, "TextView": 2, "Button": 1},
        ),
        (
            "test_126.json",
            "Open with | Play Store | Browser | Just once | Always",
            {"Layout": 10, "TextView": 3, "ListView/RecyclerView": 1, "ImageView": 2, "Button": 2},
        ),
    ],
)
def test_real_samples(
    config: dict[str, Any], filename: str,
    expected_text: str, expected_components: dict[str, int],
) -> None:
    """Đối chiếu chính xác văn bản và số node hiển thị trên một mẫu thực mỗi split."""
    raw = (config["paths"]["parser_fixtures"] / filename).read_text(encoding="utf-8")
    parser = ViewHierarchyParser(config["parser"]["max_ui_text_chars"])
    result = parser.parse(raw)
    assert result.ui_text == expected_text
    assert result.components == expected_components
    assert result.n_components == sum(expected_components.values())
    assert parser.warning_count == 0


@pytest.mark.parametrize("raw", [None, "", "{broken", "null", "[]", "{}", '{"activity": null}'])
def test_malformed_json_is_safe(raw: Any, caplog: pytest.LogCaptureFixture) -> None:
    """Đầu vào sai định dạng trả kết quả rỗng và tăng bộ đếm cảnh báo."""
    parser = ViewHierarchyParser(2000)
    for expected_count in (1, 2):
        result = parser.parse(raw)
        assert result.ui_text == ""
        assert result.components == {}
        assert parser.warning_count == expected_count
    assert "Malformed view hierarchy" in caplog.text


@pytest.mark.parametrize(("class_name", "expected"), list(COMPONENT_TYPES.items()))
def test_component_mapping(class_name: str, expected: str) -> None:
    """Nhận diện từng loại Android chuẩn trước các ancestors tổng quát."""
    node = {"class": f"android.widget.{class_name}", "ancestors": ["android.widget.TextView"]}
    assert component_type(node) == expected


def test_ancestor_fallback() -> None:
    """Nhận diện widget tùy biến qua ancestors, tránh nhận nhầm bằng chuỗi con."""
    assert component_type({"class": "custom.Login", "ancestors": ["android.widget.EditText"]}) == "EditText"
    assert component_type({"class": "custom.ButtonLayout"}) == "Layout"
    assert component_type({"class": "custom.Unknown", "ancestors": None}) == "Other"


def test_layout_ancestors_and_widget_priority() -> None:
    """Nhận Layout/ViewGroup qua ancestors mà không lấn loại widget cụ thể."""
    assert component_type({"class": "custom.Container", "ancestors": ["android.view.ViewGroup"]}) == "Layout"
    assert component_type({"class": "androidx.constraintlayout.widget.ConstraintLayout"}) == "Layout"
    assert component_type({"class": "android.widget.Button", "ancestors": ["android.view.ViewGroup"]}) == "Button"


def test_visibility_order_deduplication_and_truncation() -> None:
    """Chỉ dùng node hiển thị và chuỗi đã strip theo thứ tự, gồm mô tả dạng danh sách."""
    root = {
        "class": "android.widget.Button", "visible-to-user": True,
        "text": "  Alpha ", "content-desc": [None, "Alpha", " Beta ", 42],
        "children": [
            {"class": "android.widget.TextView", "visible-to-user": False, "text": "Hidden"},
            {"class": "android.widget.EditText", "text": "Unknown visibility"},
            {"class": "android.widget.TextView", "visible-to-user": True,
             "text": "Gamma", "content-desc": " Beta "},
        ],
    }
    parser = ViewHierarchyParser(2000)
    result = parser.parse(json.dumps(root))
    assert result.ui_text == "Alpha | Beta | Gamma"
    assert result.components == {"Button": 1, "TextView": 1}
    assert ViewHierarchyParser(12).parse(root).ui_text == "Alpha | Beta"
    assert ViewHierarchyParser(0).parse(root).ui_text == ""


def test_negative_text_limit_rejected() -> None:
    """Từ chối giới hạn văn bản không hợp lệ trong cấu hình."""
    with pytest.raises(ValueError):
        ViewHierarchyParser(-1)
