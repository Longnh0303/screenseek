"""Trích xuất UI text hiển thị và đếm các loại component Android rút gọn."""

from collections import Counter
from dataclasses import dataclass
import json
import logging
from typing import Any, Iterator

LOGGER = logging.getLogger(__name__)

COMPONENT_TYPES = {
    "Button": "Button",
    "ImageButton": "ImageButton",
    "TextView": "TextView",
    "EditText": "EditText",
    "ImageView": "ImageView",
    "CheckBox": "CheckBox",
    "RadioButton": "RadioButton",
    "Switch": "Switch/Toggle",
    "SwitchCompat": "Switch/Toggle",
    "ToggleButton": "Switch/Toggle",
    "ListView": "ListView/RecyclerView",
    "RecyclerView": "ListView/RecyclerView",
    "WebView": "WebView",
    "ProgressBar": "ProgressBar",
    "Toolbar": "Toolbar",
}


@dataclass(frozen=True)
class ParsedHierarchy:
    """Văn bản và số lượng component từ node hiển thị của một màn hình."""

    ui_text: str
    components: dict[str, int]

    @property
    def n_components(self) -> int:
        """Trả về tổng số node hiển thị, bao gồm component thuộc loại Other."""
        return sum(self.components.values())


def component_type(node: dict[str, Any]) -> str:
    """Phân loại theo class Android cụ thể, sau đó theo thứ tự ancestors."""
    ancestors = node.get("ancestors", [])
    if not isinstance(ancestors, list):
        ancestors = []
    for class_name in [node.get("class"), *ancestors]:
        if isinstance(class_name, str):
            simple_name = class_name.rsplit(".", 1)[-1]
            if simple_name in COMPONENT_TYPES:
                return COMPONENT_TYPES[simple_name]
    if any(
        isinstance(class_name, str) and ("Layout" in class_name or "ViewGroup" in class_name)
        for class_name in [node.get("class"), *ancestors]
    ):
        return "Layout"
    return "Other"


def text_values(value: Any) -> Iterator[str]:
    """Chỉ lấy chuỗi, bao gồm content-desc dạng danh sách trong RICO."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, str):
                yield item


class ViewHierarchyParser:
    """Phân tích đệ quy view hierarchy RICO và đếm cảnh báo đầu vào sai định dạng."""

    def __init__(self, max_ui_text_chars: int) -> None:
        """Đặt giới hạn văn bản theo cấu hình và khởi tạo bộ đếm cảnh báo tích lũy."""
        if max_ui_text_chars < 0:
            raise ValueError("max_ui_text_chars must be nonnegative")
        self.max_ui_text_chars = max_ui_text_chars
        self.warning_count = 0

    def parse(self, raw: str | dict[str, Any] | None) -> ParsedHierarchy:
        """Trích xuất văn bản và component; JSON sai định dạng cho kết quả rỗng."""
        try:
            hierarchy = json.loads(raw) if isinstance(raw, str) else raw
            if not isinstance(hierarchy, dict):
                raise ValueError("view hierarchy must be a JSON object")
            root = hierarchy
            if "activity" in hierarchy:
                activity = hierarchy["activity"]
                if not isinstance(activity, dict):
                    raise ValueError("activity must be an object")
                root = activity.get("root")
            elif "root" in hierarchy:
                root = hierarchy["root"]
            if not isinstance(root, dict) or "class" not in root:
                raise ValueError("view hierarchy has no root node with a class")
            texts: dict[str, None] = {}
            components: Counter[str] = Counter()

            def visit(node: dict[str, Any]) -> None:
                """Duyệt mọi node con, chỉ trích xuất node được đánh dấu hiển thị."""
                if node.get("visible-to-user") is True:
                    components[component_type(node)] += 1
                    for key in ("text", "content-desc"):
                        for value in text_values(node.get(key)):
                            stripped = value.strip()
                            if stripped:
                                texts.setdefault(stripped, None)
                children = node.get("children", [])
                if isinstance(children, list):
                    for child in children:
                        if isinstance(child, dict):
                            visit(child)

            visit(root)
            return ParsedHierarchy(
                " | ".join(texts)[:self.max_ui_text_chars], dict(components)
            )
        except (ValueError, TypeError, RecursionError) as error:
            self.warning_count += 1
            LOGGER.warning("Malformed view hierarchy #%d: %s", self.warning_count, error)
            return ParsedHierarchy("", {})
