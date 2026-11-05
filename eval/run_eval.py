"""Đánh giá Text→Image, Image→Image, fusion và chỉ mục trên dữ liệu thật."""

import argparse
import logging
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.config import load_config
from screenseek.evaluation import run_evaluation


def main() -> None:
    """Đọc cấu hình và chạy giao thức đánh giá đầy đủ."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    run_evaluation(load_config(args.config))


if __name__ == "__main__":
    main()
