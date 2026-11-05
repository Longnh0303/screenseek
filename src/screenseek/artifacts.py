"""Tiện ích ghi bằng chứng và kiểm tra thứ tự dữ liệu cho Phase 2."""

import hashlib
import json
from pathlib import Path
from typing import Any

from screenseek.db import ScreenDatabase


def read_screens(config: dict[str, Any]) -> list[dict[str, Any]]:
    """Đọc metadata theo ID ổn định mà không thay đổi dữ liệu nguồn."""
    with ScreenDatabase(config["paths"]["database"]) as database:
        return [dict(row) for row in database.connection.execute("SELECT * FROM screens ORDER BY screen_id")]


def fingerprint(value: Any) -> str:
    """Băm nội dung để tránh tái sử dụng cache khác dữ liệu hoặc cấu hình."""
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Ghi JSON UTF-8 qua tệp tạm rồi thay thế nguyên tử."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def markdown_table(headers: list[str], rows: list[list[Any]]) -> str:
    """Tạo bảng Markdown, bảo vệ ký tự phân cách trong nội dung."""
    def clean(value: Any) -> str:
        """Chuẩn hóa một ô để không làm vỡ bảng."""
        if value is None:
            return "—"
        return str(value).replace("|", "/").replace("\n", " ")
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    lines.extend("| " + " | ".join(clean(value) for value in row) + " |" for row in rows)
    return "\n".join(lines)
