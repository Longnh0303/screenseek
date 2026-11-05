"""Lưu trữ SQLite và các hàm tra cứu màn hình có thứ tự."""

from dataclasses import asdict, dataclass
from pathlib import Path
import sqlite3
from types import TracebackType
from typing import Any, Iterator, Sequence


@dataclass(frozen=True)
class ScreenRecord:
    """Màn hình đã chuẩn bị với caption và số lượng component được tuần tự hóa JSON."""

    screen_id: int
    split: str
    app_package: str
    captions_json: str
    caption_main: str
    ui_text: str
    components_json: str
    n_components: int
    image_path: str
    semantic_image_path: str | None
    width: int
    height: int
    category: str = ""
    play_store_name: str = ""


class ScreenDatabase:
    """Quản lý bảng screens mà không ghi cứng đường dẫn trong code."""

    def __init__(self, path: Path) -> None:
        """Mở database theo cấu hình và bảo đảm schema cùng index tồn tại."""
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS screens (
                screen_id INTEGER PRIMARY KEY,
                split TEXT,
                app_package TEXT,
                captions_json TEXT,
                caption_main TEXT,
                ui_text TEXT,
                components_json TEXT,
                n_components INTEGER,
                image_path TEXT,
                semantic_image_path TEXT,
                width INTEGER,
                height INTEGER
            );
            CREATE INDEX IF NOT EXISTS idx_screens_split ON screens(split);
            CREATE INDEX IF NOT EXISTS idx_screens_app_package ON screens(app_package);
            """
        )
        columns = {row["name"] for row in self.connection.execute("PRAGMA table_info(screens)")}
        for name, declaration in (
            ("category", "TEXT"), ("play_store_name", "TEXT"), ("cluster_id", "INTEGER"),
        ):
            if name not in columns:
                self.connection.execute(f"ALTER TABLE screens ADD COLUMN {name} {declaration}")
        self.connection.commit()

    def __enter__(self) -> "ScreenDatabase":
        """Trả về database để sử dụng trong context manager."""
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Commit khi thành công, rollback khi thất bại và đóng kết nối."""
        try:
            if exception_type is None:
                self.connection.commit()
            else:
                self.connection.rollback()
        finally:
            self.connection.close()

    def upsert(self, screen: ScreenRecord) -> None:
        """Thêm màn hình hoặc cập nhật toàn bộ giá trị mà không tạo ID trùng."""
        values = asdict(screen)
        columns = list(values)
        updates = ", ".join(
            f"{column}=excluded.{column}" for column in columns if column != "screen_id"
        )
        placeholders = ", ".join(f":{column}" for column in columns)
        self.connection.execute(
            f"INSERT INTO screens ({', '.join(columns)}) VALUES ({placeholders}) "
            f"ON CONFLICT(screen_id) DO UPDATE SET {updates}",
            values,
        )

    def commit(self) -> None:
        """Ghi bền vững một batch đã hoàn tất."""
        self.connection.commit()

    def get_screen(self, screen_id: int) -> dict[str, Any] | None:
        """Lấy một màn hình; trả về None nếu ID không tồn tại."""
        row = self.connection.execute(
            "SELECT * FROM screens WHERE screen_id = ?", (screen_id,)
        ).fetchone()
        return dict(row) if row else None

    def get_screens(self, screen_ids: Sequence[int]) -> list[dict[str, Any]]:
        """Lấy ID đã có theo thứ tự yêu cầu, giữ ID lặp và bỏ qua ID không tồn tại."""
        found: dict[int, dict[str, Any]] = {}
        limit = self.connection.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER)
        for offset in range(0, len(screen_ids), limit):
            batch = screen_ids[offset:offset + limit]
            placeholders = ", ".join("?" for _ in batch)
            rows = self.connection.execute(
                f"SELECT * FROM screens WHERE screen_id IN ({placeholders})", tuple(batch)
            )
            found.update((row["screen_id"], dict(row)) for row in rows)
        return [found[screen_id] for screen_id in screen_ids if screen_id in found]

    def iter_split(self, split: str) -> Iterator[dict[str, Any]]:
        """Duyệt màn hình của split theo ID tăng dần mà không nạp toàn bộ bản ghi."""
        cursor = self.connection.execute(
            "SELECT * FROM screens WHERE split = ? ORDER BY screen_id", (split,)
        )
        for row in cursor:
            yield dict(row)

    def count(self) -> int:
        """Trả về tổng số màn hình đã lưu."""
        return self.connection.execute("SELECT COUNT(*) FROM screens").fetchone()[0]
