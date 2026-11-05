"""Chạy Bước 0 Phase 3 bằng embedding và ranks có sẵn, không encode lại."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.config import load_config
from screenseek.phase3_evaluation import run_supplement


def main() -> None:
    """Ghi bảng bổ sung và đổi tên cụm, giữ nguyên kết quả Phase 2."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    args = parser.parse_args()
    result = run_supplement(load_config(args.config))
    print(f"Same-app queries: {result['same_app']['queries']}; bootstrap iterations: {result['bootstrap']['iterations']}")


if __name__ == "__main__":
    main()
