"""Quay video demo bằng Chromium headless và luôn dừng server do script tạo."""

import argparse
from datetime import datetime
import json
import logging
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

from dotenv import load_dotenv
from playwright.sync_api import Page, expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.artifacts import write_json
from screenseek.config import load_config

LOGGER = logging.getLogger(__name__)
CHAT_TURNS = [
    ("Tìm vài màn hình đặt món ăn có nút thêm vào giỏ", "search_screens"),
    ("Màn hình thứ 2 có những thành phần gì?", "get_screen_detail"),
    ("So sánh màn hình 1 và 3", "compare_screens"),
]


def select_test_image(config: dict[str, Any]) -> Path:
    """Chỉ nhận ảnh tồn tại và thực sự thuộc split test trong SQLite."""
    database_uri = config["paths"]["database"].as_uri() + "?mode=ro"
    with sqlite3.connect(database_uri, uri=True) as connection:
        row = connection.execute(
            "SELECT image_path FROM screens WHERE screen_id = ? AND split = 'test'",
            (config["demo_video"]["test_screen_id"],),
        ).fetchone()
    if row is None:
        raise ValueError("Configured demo screen is not in the test split")
    image = config["paths"]["project_root"] / row[0]
    if not image.is_file():
        raise FileNotFoundError(image)
    return image


def stop_server(server: subprocess.Popen) -> None:
    """Dừng riêng cây tiến trình được script tạo, không đụng server khác."""
    if server.poll() is None:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(server.pid), "/T", "/F"],
                           capture_output=True, check=True)
        else:
            server.terminate()
        try:
            server.wait(timeout=20)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=10)


def wait_for_server(server: subprocess.Popen, url: str, timeout: float) -> None:
    """Đợi HTTP sẵn sàng nhưng thoát sớm khi tiến trình đã lỗi."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError("Application exited; inspect logs/demo_server.log")
        try:
            with urlopen(url, timeout=2):
                return
        except (URLError, TimeoutError):
            time.sleep(0.5)
    raise TimeoutError("Application startup timed out; inspect logs/demo_server.log")


def record_flow(page: Page, url: str, image: Path, settings: dict[str, Any], evidence: dict[str, Any]) -> None:
    """Thao tác trên UI thật và đợi callback hoàn tất ở cả ba lượt chat."""
    started = time.monotonic()
    pause = settings["pause_seconds"]
    page.goto(url, wait_until="domcontentloaded")
    expect(page.get_by_role("tab", name="Tìm bằng văn bản", exact=True)).to_be_visible()
    panel = page.locator('[role="tabpanel"]:visible')
    page.wait_for_timeout(pause * 1000)
    query = page.get_by_role("textbox", name="Mô tả giao diện", exact=True)
    query.press_sequentially("login screen with google button", delay=settings["typing_delay_ms"])
    page.wait_for_timeout(pause * 1000)
    page.get_by_role("button", name="Tìm màn hình", exact=True).click()
    first_result = panel.get_by_role("button", name="Thumbnail 1 of 12", exact=True)
    expect(first_result).to_be_visible()
    page.wait_for_timeout(pause * 1000)
    first_result.click()
    expect(panel.get_by_role("heading", name="[#", exact=False)).to_be_visible()
    page.wait_for_timeout(pause * 1000)
    panel.get_by_text("Components và văn bản UI", exact=True).click()
    expect(panel.get_by_role("textbox", name="Văn bản từ view hierarchy", exact=True)).to_be_visible()
    page.wait_for_timeout(pause * 1000)
    evidence["flows"].append("text_search_and_detail")

    page.get_by_role("tab", name="Tìm bằng ảnh", exact=True).click()
    page.wait_for_timeout(pause * 1000)
    panel.locator('input[type="file"]').set_input_files(str(image))
    expect(panel.get_by_role("button", name="Remove Image", exact=True)).to_be_visible()
    page.wait_for_timeout(pause * 1000)
    panel.get_by_role("button", name="Tìm ảnh tương tự", exact=True).click()
    expect(first_result).to_be_visible()
    page.wait_for_timeout(pause * 1000)
    first_result.click()
    expect(panel.get_by_role("heading", name="[#", exact=False)).to_be_visible()
    page.wait_for_timeout(pause * 1000)
    evidence["flows"].append("test_image_upload_search_and_detail")

    page.get_by_role("tab", name="Trợ lý", exact=True).click()
    textbox = page.get_by_role("textbox", name="Mô tả giao diện hoặc đính kèm ảnh…", exact=True)
    conversation = page.get_by_role("log")
    page.wait_for_timeout(pause * 1000)
    for text, tool in CHAT_TURNS:
        textbox.press_sequentially(text, delay=settings["typing_delay_ms"])
        page.wait_for_timeout(pause * 500)
        page.get_by_role("button", name="Submit", exact=True).click()
        expect(textbox).to_have_value("")
        expect(panel.get_by_text(tool + " ·", exact=False)).to_be_visible()
        expect(conversation.get_by_text(text, exact=True)).to_be_attached()
        transcript = conversation.inner_text()
        if "[#" not in transcript:
            raise AssertionError("Assistant response is missing screen citations")
        evidence["chat_turns"].append({"query": text, "tool": tool, "transcript": transcript})
        LOGGER.info("Completed chat turn: %s", tool)
        page.wait_for_timeout(settings["answer_pause_seconds"] * 1000)
    evidence["flows"].append("chat_search_detail_compare")
    remaining = settings["minimum_duration_seconds"] - (time.monotonic() - started)
    if remaining > 0:
        page.wait_for_timeout(remaining * 1000)
    evidence["duration_seconds"] = round(time.monotonic() - started, 2)


def export_video(source: Path, output: Path) -> tuple[Path, str]:
    """Chuyển H.264 nếu có ffmpeg; giữ WebM nguyên bản khi không chuyển được."""
    output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        temporary = output.with_name(output.stem + ".encoding.mp4")
        try:
            subprocess.run([ffmpeg, "-y", "-i", str(source), "-an", "-c:v", "libx264",
                            "-preset", "fast", "-crf", "23", "-pix_fmt", "yuv420p",
                            "-movflags", "+faststart", str(temporary)],
                           check=True, capture_output=True, timeout=180)
            temporary.replace(output)
            return output, "Đã chuyển sang MP4/H.264 bằng ffmpeg."
        except (subprocess.SubprocessError, OSError):
            LOGGER.warning("MP4 conversion failed; retaining original WebM")
            temporary.unlink(missing_ok=True)
            reason = "ffmpeg không chuyển được H.264; giữ video WebM nguyên bản."
    else:
        reason = "Không có ffmpeg trong PATH; giữ video WebM nguyên bản."
    destination = output.with_suffix(".webm")
    shutil.copyfile(source, destination)
    return destination, reason


def ignore_large_video(root: Path, video: Path) -> bool:
    """Thêm đúng đường dẫn video vào gitignore khi vượt 50 MB."""
    if video.stat().st_size <= 50_000_000:
        return False
    ignore_file = root / ".gitignore"
    content = ignore_file.read_text(encoding="utf-8") if ignore_file.exists() else ""
    entry = "/" + video.relative_to(root).as_posix()
    if entry not in content.splitlines():
        ignore_file.write_text(content.rstrip("\n") + "\n" + entry + "\n", encoding="utf-8")
    return True


def write_report(root: Path, settings: dict[str, Any], evidence: dict[str, Any], video: Path, note: str) -> None:
    """Ghi báo cáo nghiệm thu ngắn bằng tiếng Việt."""
    report = root / settings["report"]
    report.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Phase 4 — Video demo dự phòng", "",
             f"- Thời điểm: {datetime.now().astimezone().isoformat(timespec='seconds')}.",
             f"- Video: `{video.relative_to(root).as_posix()}`; {evidence['duration_seconds']:.1f} giây; "
             f"{video.stat().st_size / 1_000_000:.2f} MB; Chromium headless 1440×900, DPR=1; không có âm thanh.",
             f"- Định dạng: {note}",
             "- Đã tìm `login screen with google button`, mở panel chi tiết và Components; "
             f"upload `{evidence['test_image']}` (SQLite xác nhận split test), tìm ảnh tương tự và mở chi tiết.",
             "- Ba lượt Trợ lý đã đợi trả lời đầy đủ, có citation màn hình:"]
    lines.extend(f"  {index}. {text} → `{tool}`." for index, (text, tool) in enumerate(CHAT_TURNS, 1))
    lines.extend([f"- Lỗi JavaScript: {len(evidence['console_errors'])}; HTTP ≥400: {len(evidence['failed_http_responses'])}.",
                  f"- Bằng chứng UI, transcript và PID: `{settings['evidence']}`; log server: `logs/demo_server.log` (gitignore).",
                  f"- Server do script tạo đã dừng: {'có' if evidence['server_stopped'] else 'chưa xác nhận'}.",
                  f"- Video vượt 50 MB: {'có; đã thêm vào .gitignore' if evidence['gitignored'] else 'không; không cần đổi .gitignore'}.",
                  "- Chạy lại: `.venv/Scripts/python.exe scripts/11_record_demo.py`.",
                  "- Không sửa `report/` hoặc `slides/`; không commit.", ""])
    report.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    """Kiểm tra đầu vào, quản lý server, quay và xuất video cùng bằng chứng."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    args = parser.parse_args()
    config = load_config(args.config)
    root = config["paths"]["project_root"]
    settings = config["demo_video"]
    load_dotenv(root / ".env", override=False)
    if not os.environ.get("OPENAI_API_KEY", "").strip():
        raise RuntimeError("OPENAI_API_KEY is required for the three real assistant turns")
    image = select_test_image(config)
    host, port = config["app"]["host"], config["app"]["port"]
    if host not in {"127.0.0.1", "localhost"}:
        raise ValueError("Video recording only supports a localhost server")
    with socket.socket() as probe:
        if probe.connect_ex((host, port)) == 0:
            raise RuntimeError("Application port is already in use; existing server left untouched")
    log_directory = root / config["assistant"]["log_directory"]
    log_directory.mkdir(parents=True, exist_ok=True)
    evidence = {"url": f"http://{host}:{port}", "viewport": settings["viewport"],
                "test_image": image.relative_to(root).as_posix(), "test_split": "test",
                "flows": [], "chat_turns": [], "console_errors": [], "failed_http_responses": []}
    evidence_path = root / settings["evidence"]
    with (log_directory / "demo_server.log").open("w", encoding="utf-8") as logfile:
        server = subprocess.Popen([sys.executable, str(root / "scripts/run_app.py"), "--config", str(args.config.resolve())],
                                  cwd=root, stdout=logfile, stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
        evidence["server_pid"] = server.pid
        try:
            wait_for_server(server, evidence["url"], settings["startup_timeout_seconds"])
            with tempfile.TemporaryDirectory(prefix="screenseek-demo-") as temporary_directory:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(headless=True)
                    try:
                        width, height = settings["viewport"]
                        context = browser.new_context(viewport={"width": width, "height": height},
                                                      device_scale_factor=1, record_video_dir=temporary_directory,
                                                      record_video_size={"width": width, "height": height})
                        try:
                            page = context.new_page()
                            page.set_default_timeout(settings["action_timeout_seconds"] * 1000)
                            expect.set_options(timeout=settings["action_timeout_seconds"] * 1000)
                            page.on("pageerror", lambda error: evidence["console_errors"].append(str(error)))
                            page.on("response", lambda response: evidence["failed_http_responses"].append(
                                {"url": response.url.split("?")[0], "status": response.status}) if response.status >= 400 else None)
                            evidence["browser"] = browser.version
                            record_flow(page, evidence["url"], image, settings, evidence)
                            video = page.video
                        finally:
                            context.close()
                        output, note = export_video(Path(video.path()), root / settings["output"])
                    finally:
                        browser.close()
        finally:
            stop_server(server)
            evidence["server_stopped"] = server.poll() is not None
            write_json(evidence_path, evidence)
    evidence["gitignored"] = ignore_large_video(root, output)
    evidence["output"] = output.relative_to(root).as_posix()
    write_json(evidence_path, evidence)
    write_report(root, settings, evidence, output, note)
    print(json.dumps({"video": evidence["output"], "duration_seconds": evidence["duration_seconds"],
                      "server_stopped": evidence["server_stopped"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    main()
