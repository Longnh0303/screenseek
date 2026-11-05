"""Cấu hình test dùng chung và xác định gói trong dự án."""

from copy import deepcopy
from pathlib import Path
import sys
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.config import load_config


@pytest.fixture
def config() -> dict[str, Any]:
    """Đọc cấu hình thực của dự án cho các test parser xác định."""
    return load_config(Path(__file__).resolve().parents[1] / "configs" / "config.yaml")


@pytest.fixture
def isolated_config(config: dict[str, Any], tmp_path: Path) -> dict[str, Any]:
    """Chuyển dữ liệu sinh ra vào thư mục tạm của pytest, giữ đường dẫn fixture."""
    isolated = deepcopy(config)
    root = config["paths"]["project_root"]
    for name, path in config["paths"].items():
        if name != "parser_fixtures":
            isolated["paths"][name] = tmp_path / path.relative_to(root)
    isolated["images"]["longest_side"] = 64
    isolated["build"]["workers"] = 2
    isolated["build"]["batch_size"] = 2
    isolated["database"]["commit_every"] = 2
    return isolated
