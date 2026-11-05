"""Chạy ứng dụng ScreenSeek cục bộ; chỉ mở chia sẻ khi có cờ --share."""

import argparse
import logging
from pathlib import Path
import sys

import gradio as gr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.app import CSS, create_app
from screenseek.search import get_engine


def main() -> None:
    """Warm-up một lần và bảo đảm đóng server khi thoát ứng dụng."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    parser.add_argument("--share", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    engine = get_engine(args.config)
    demo = create_app(engine)
    try:
        demo.launch(server_name=engine.config["app"]["host"], server_port=engine.config["app"]["port"],
                    share=args.share, allowed_paths=[str(engine.config["paths"]["images"])],
                    blocked_paths=[str(engine.config["paths"]["project_root"] / ".env"), str(engine.config["paths"]["project_root"] / "logs")],
                    css=CSS, theme=gr.themes.Base(primary_hue="blue", neutral_hue="slate", font=["Segoe UI", "Arial", "sans-serif"]),
                    footer_links=[], max_file_size="15mb")
    finally:
        demo.close()


if __name__ == "__main__":
    main()
