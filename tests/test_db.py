"""Kiểm tra schema SQLite, upsert idempotent, thứ tự tra cứu và transaction."""

from dataclasses import replace
from pathlib import Path

import pytest

from screenseek.db import ScreenDatabase, ScreenRecord


def sample_record(screen_id: int, split: str = "train") -> ScreenRecord:
    """Trả về bản ghi ngắn có schema giống bộ tạo dữ liệu thực."""
    return ScreenRecord(
        screen_id, split, "org.example", '["caption"]', "caption", "Visible text",
        '{"TextView": 1}', 1, f"data/images/{screen_id}.jpg", None, 576, 1024,
    )


def test_schema_upsert_and_helpers(tmp_path: Path) -> None:
    """Giữ một bản ghi mỗi ID và bảo toàn thứ tự khi tra cứu nhiều màn hình."""
    with ScreenDatabase(tmp_path / "db" / "screens.db") as database:
        database.upsert(sample_record(1))
        database.upsert(sample_record(2, "val"))
        database.upsert(replace(sample_record(1), caption_main="updated"))
        assert database.count() == 2
        assert database.get_screen(1)["caption_main"] == "updated"
        assert database.get_screen(99) is None
        assert [row["screen_id"] for row in database.get_screens([2, 99, 1, 2])] == [2, 1, 2]
        assert database.get_screens([]) == []
        assert [row["screen_id"] for row in database.iter_split("train")] == [1]
        assert list(database.iter_split("' OR 1=1 --")) == []
        indexes = {row["name"] for row in database.connection.execute("PRAGMA index_list(screens)")}
        assert {"idx_screens_split", "idx_screens_app_package"} <= indexes


def test_failed_transaction_rolls_back(tmp_path: Path) -> None:
    """Không để lại bản ghi màn hình chưa commit sau ngoại lệ."""
    path = tmp_path / "screens.db"
    with pytest.raises(RuntimeError):
        with ScreenDatabase(path) as database:
            database.upsert(sample_record(1))
            raise RuntimeError("simulated failure")
    with ScreenDatabase(path) as database:
        assert database.count() == 0
