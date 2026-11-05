"""Chụp bốn màn hình bằng Playwright và luôn dừng server do script tạo."""

import argparse
from contextlib import nullcontext
import json
import logging
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.artifacts import read_screens, write_json
from screenseek.config import load_config

LOGGER = logging.getLogger(__name__)


def main() -> None:
    """Tương tác bằng điều khiển UI thật, không gọi tắt API ứng dụng."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    parser.add_argument("--existing-server", action="store_true", help="Dùng server đang mở; người chạy chịu trách nhiệm dừng server đó.")
    args = parser.parse_args()
    config = load_config(args.config)
    root = config["paths"]["project_root"]
    url = f"http://{config['app']['host']}:{config['app']['port']}"
    server = None
    console_errors = []
    failed_requests = []
    screenshots = []
    directory = config["paths"]["figures"]
    directory.mkdir(parents=True, exist_ok=True)
    log_directory = root / config["assistant"]["log_directory"]
    log_directory.mkdir(parents=True, exist_ok=True)
    log_context = (log_directory / "capture_server.log").open("w", encoding="utf-8") if not args.existing_server else nullcontext()
    with log_context as logfile:
        try:
            if not args.existing_server:
                try:
                    with urlopen(url, timeout=2):
                        raise RuntimeError("Port is already in use; stop the existing server or pass --existing-server")
                except (URLError, TimeoutError):
                    pass
                server = subprocess.Popen([sys.executable, str(root / "scripts/run_app.py"), "--config", str(args.config.resolve())],
                                          cwd=root, stdout=logfile, stderr=subprocess.STDOUT,
                                          creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
            deadline = time.monotonic() + 180
            while True:
                try:
                    with urlopen(url, timeout=2):
                        break
                except (URLError, TimeoutError):
                    if time.monotonic() > deadline or server is not None and server.poll() is not None:
                        raise RuntimeError("Application failed to start; inspect logs/capture_server.log")
                    time.sleep(0.5)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                try:
                    width, height = config["phase3_evaluation"]["screenshot_viewport"]
                    page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=config["phase3_evaluation"]["screenshot_scale"])
                    page.on("pageerror", lambda error: console_errors.append(str(error)))
                    page.on("response", lambda response: failed_requests.append({"url": response.url, "status": response.status}) if response.status >= 400 else None)
                    page.goto(url, wait_until="domcontentloaded")
                    expect(page.get_by_role("tab", name="Tìm bằng văn bản", exact=True)).to_be_visible(timeout=60000)
                    panel = page.locator('[role="tabpanel"]:visible')
                    page.get_by_role("textbox", name="Mô tả giao diện", exact=True).fill("login screen with google button")
                    page.get_by_role("button", name="Tìm màn hình", exact=True).click()
                    expect(panel.get_by_role("button", name="Thumbnail 1 of 12", exact=True)).to_be_visible(timeout=30000)
                    panel.get_by_role("button", name="Thumbnail 1 of 12", exact=True).click()
                    expect(panel.get_by_role("heading", name="[#", exact=False)).to_be_visible(timeout=30000)
                    page.screenshot(path=str(directory / "ui_text_search.png"))
                    screenshots.append("ui_text_search.png")

                    page.get_by_role("tab", name="Tìm bằng ảnh", exact=True).click()
                    example = next(row for row in read_screens(config) if row["split"] == "test")
                    panel.locator('input[type="file"]').set_input_files(str(root / example["image_path"]))
                    expect(panel.get_by_role("button", name="Remove Image", exact=True)).to_be_visible(timeout=30000)
                    panel.get_by_role("button", name="Tìm ảnh tương tự", exact=True).click()
                    expect(panel.get_by_role("button", name="Thumbnail 1 of 12", exact=True)).to_be_visible(timeout=30000)
                    panel.get_by_role("button", name="Thumbnail 1 of 12", exact=True).click()
                    expect(panel.get_by_role("heading", name="[#", exact=False)).to_be_visible(timeout=30000)
                    page.screenshot(path=str(directory / "ui_image_search.png"))
                    screenshots.append("ui_image_search.png")

                    page.get_by_role("tab", name="Trợ lý", exact=True).click()
                    textbox = page.get_by_role("textbox", name="Mô tả giao diện hoặc đính kèm ảnh…", exact=True)
                    for turn_index, (text, tool) in enumerate([
                        ("Tìm cho tôi vài màn hình đăng nhập bằng Google", "search_screens"),
                        ("Màn hình thứ 2 có những thành phần gì?", "get_screen_detail"),
                        ("So sánh màn hình 1 và 3", "compare_screens"),
                    ], 1):
                        textbox.fill(text)
                        page.get_by_role("button", name="Submit", exact=True).click()
                        expect(textbox).to_have_value("", timeout=90000)
                        expect(panel.get_by_text(tool + " ·", exact=False)).to_be_visible(timeout=90000)
                        expect(page.get_by_role("log").get_by_text(text, exact=True)).to_be_attached()
                        if turn_index == 2:
                            page.screenshot(path=str(directory / "ui_chatbot.png"))
                    transcript = page.get_by_role("log").inner_text()
                    if "[#" not in transcript:
                        raise AssertionError("Assistant response is missing screen citations")
                    screenshots.append("ui_chatbot.png")
                    page.get_by_role("button", name="Cuộc trò chuyện mới", exact=True).click()
                    expect(page.get_by_role("log").get_by_text("Bạn muốn khám phá giao diện nào?", exact=True)).to_be_visible()

                    panel.locator('input[type="file"]').set_input_files(str(root / example["image_path"]))
                    textbox.fill("Tìm giao diện tương tự ảnh đính kèm")
                    page.get_by_role("button", name="Submit", exact=True).click()
                    expect(textbox).to_have_value("", timeout=90000)
                    expect(panel.get_by_text("search_by_image ·", exact=False)).to_be_visible(timeout=90000)
                    expect(panel.get_by_role("button", name="Thumbnail 1 of 5", exact=True)).to_be_visible()
                    expect(page.get_by_role("log").locator("img").first).to_be_visible()
                    page.get_by_role("button", name="Cuộc trò chuyện mới", exact=True).click()
                    expect(page.get_by_role("log").get_by_text("Bạn muốn khám phá giao diện nào?", exact=True)).to_be_visible()

                    page.get_by_role("tab", name="Giới thiệu", exact=True).click()
                    expect(panel.get_by_role("table")).to_be_visible()
                    page.screenshot(path=str(directory / "ui_about.png"))
                    screenshots.append("ui_about.png")
                    write_json(config["paths"]["evaluation"] / "ui_validation.json",
                               {"url": url, "viewport": [width, height], "device_scale_factor": config["phase3_evaluation"]["screenshot_scale"],
                                "browser": browser.version, "screenshots": screenshots, "console_errors": console_errors,
                                "failed_http_responses": failed_requests, "chat_transcript": transcript,
                                "flows": ["text_search_and_detail", "image_upload_search_and_detail", "chat_search_detail_compare", "reset_session", "chat_image_upload_and_search", "about_results"]})
                finally:
                    browser.close()
        finally:
            if server is not None:
                if sys.platform == "win32":
                    subprocess.run(["taskkill", "/PID", str(server.pid), "/T", "/F"], check=False, capture_output=True)
                else:
                    server.terminate()
                server.wait(timeout=20)
    print(json.dumps({"screenshots": screenshots, "console_errors": console_errors, "failed_http_responses": failed_requests}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
