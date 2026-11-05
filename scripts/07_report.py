"""Tổng hợp bảy mục báo cáo Phase 2 và chạy ba truy vấn demo thật."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.config import load_config
from screenseek.reporting import write_phase2_report


def main() -> None:
    """Đọc artefact đã chạy và ghi báo cáo nghiệm thu bằng tiếng Việt."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    args = parser.parse_args()
    write_phase2_report(load_config(args.config))


if __name__ == "__main__":
    main()
