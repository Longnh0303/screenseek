"""Tạo dataset đã kiểm tra, database SQLite, báo cáo EDA và ba biểu đồ."""

import argparse
import json
import logging
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.config import load_config
from screenseek.data import DatasetStopError, build_dataset
from screenseek.stats import write_statistics


def main() -> int:
    """Tạo mọi split đã cấu hình, chỉ sinh thống kê sau khi kiểm tra số bản ghi."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path,
        default=Path(__file__).resolve().parents[1] / "configs" / "config.yaml",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    config = load_config(args.config)
    random.seed(config["seed"])
    try:
        summary = build_dataset(config)
    except DatasetStopError as error:
        logging.error("%s", error)
        return 2
    write_statistics(config, summary)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
