"""Phân cụm toàn bộ màn hình CLIP và tạo báo cáo/hình diễn giải."""

import argparse
import logging
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.clustering import run_clustering
from screenseek.config import load_config


def main() -> None:
    """Chạy chọn K và cập nhật cluster_id trong SQLite."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    run_clustering(load_config(args.config))


if __name__ == "__main__":
    main()
