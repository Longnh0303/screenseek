"""Tạo embedding CLIP cùng chỉ mục Flat, có cache để chạy lại an toàn."""

import argparse
import logging
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.config import load_config
from screenseek.embed import build_embeddings


def main() -> None:
    """Chạy toàn bộ model và biến thể theo YAML."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    config = load_config(args.config)
    build_embeddings(config)
    from screenseek.index import build_indexes
    build_indexes(config)


if __name__ == "__main__":
    main()
