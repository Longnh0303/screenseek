"""Đọc cấu hình dùng chung và xác định đường dẫn tương đối theo dự án."""

from pathlib import Path
import os
from typing import Any

import yaml


def load_config(config_path: Path) -> dict[str, Any]:
    """Đọc YAML và xác định đường dẫn cấu hình theo thư mục gốc dự án."""
    config_path = config_path.resolve()
    with config_path.open(encoding="utf-8") as config_file:
        config: dict[str, Any] = yaml.safe_load(config_file)
    root = (config_path.parent / config["paths"]["project_root"]).resolve()
    config["paths"] = {
        name: root if name == "project_root" else (root / value).resolve()
        for name, value in config["paths"].items()
    }
    return config


def configure_hf_cache(config: dict[str, Any]) -> None:
    """Lưu cache Hugging Face Hub và datasets trong thư mục raw đã cấu hình."""
    os.environ["HF_HOME"] = str(config["paths"]["raw"])
    os.environ["HF_HUB_CACHE"] = str(config["paths"]["hub_cache"])
    os.environ["HF_DATASETS_CACHE"] = str(config["paths"]["datasets_cache"])
