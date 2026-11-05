"""Tìm màn hình từ truy vấn văn bản với BM25, CLIP hoặc fusion."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.search import SearchEngine


def main() -> None:
    """In bản tóm tắt JSON kết quả để kiểm tra và tích hợp."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--mode", choices=["hybrid", "rrf", "bm25", "clip", "weighted"], default="hybrid")
    parser.add_argument("-k", type=int, default=10)
    parser.add_argument("--gallery", choices=["all", "test"], default="all")
    parser.add_argument("--category")
    parser.add_argument("--app")
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    args = parser.parse_args()
    engine = SearchEngine(args.config)
    print(json.dumps(engine.search_text(args.query, args.k, args.mode, args.gallery, args.category, args.app), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
