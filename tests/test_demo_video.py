"""Kiểm tra chọn ảnh test, xuất video và dọn server của Phase 4."""

import importlib.util
from pathlib import Path
import sqlite3
import subprocess
from unittest.mock import Mock

import pytest


@pytest.fixture
def recorder():
    """Nạp script có tiền tố số mà không chạy main."""
    path = Path(__file__).resolve().parents[1] / "scripts/11_record_demo.py"
    spec = importlib.util.spec_from_file_location("record_demo", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def demo_config(tmp_path):
    """Tạo SQLite tối thiểu phân biệt ảnh train và test."""
    database = tmp_path / "screens.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE screens (screen_id INTEGER, split TEXT, image_path TEXT)")
        connection.executemany("INSERT INTO screens VALUES (?, ?, ?)",
                               [(118, "test", "118.jpg"), (30296, "train", "30296.jpg")])
    (tmp_path / "118.jpg").write_bytes(b"test")
    return {"paths": {"project_root": tmp_path, "database": database}, "demo_video": {"test_screen_id": 118}}


def test_select_real_test_image(recorder, demo_config):
    assert recorder.select_test_image(demo_config).name == "118.jpg"


def test_reject_train_image(recorder, demo_config):
    demo_config["demo_video"]["test_screen_id"] = 30296
    with pytest.raises(ValueError, match="test split"):
        recorder.select_test_image(demo_config)


def test_reject_missing_image(recorder, demo_config):
    (demo_config["paths"]["project_root"] / "118.jpg").unlink()
    with pytest.raises(FileNotFoundError):
        recorder.select_test_image(demo_config)


def test_webm_fallback_without_ffmpeg(recorder, tmp_path, monkeypatch):
    source = tmp_path / "source.webm"
    source.write_bytes(b"video")
    monkeypatch.setattr(recorder.shutil, "which", lambda name: None)
    output, note = recorder.export_video(source, tmp_path / "docs/demo.mp4")
    assert output.suffix == ".webm"
    assert output.read_bytes() == b"video"
    assert "PATH" in note


def test_webm_fallback_on_conversion_error(recorder, tmp_path, monkeypatch):
    source = tmp_path / "source.webm"
    source.write_bytes(b"video")
    monkeypatch.setattr(recorder.shutil, "which", lambda name: "ffmpeg")
    run = Mock(side_effect=subprocess.CalledProcessError(1, "ffmpeg"))
    monkeypatch.setattr(recorder.subprocess, "run", run)
    output, note = recorder.export_video(source, tmp_path / "demo.mp4")
    assert output.read_bytes() == b"video"
    assert "không chuyển" in note
    assert not (tmp_path / "demo.encoding.mp4").exists()


def test_successful_mp4_export(recorder, tmp_path, monkeypatch):
    source = tmp_path / "source.webm"
    source.write_bytes(b"video")
    monkeypatch.setattr(recorder.shutil, "which", lambda name: "ffmpeg")

    def convert(command, **kwargs):
        Path(command[-1]).write_bytes(b"mp4")

    monkeypatch.setattr(recorder.subprocess, "run", convert)
    output, note = recorder.export_video(source, tmp_path / "demo.mp4")
    assert output.read_bytes() == b"mp4"
    assert "H.264" in note


def test_small_video_does_not_change_gitignore(recorder, tmp_path):
    video = tmp_path / "demo.webm"
    video.write_bytes(b"small")
    assert recorder.ignore_large_video(tmp_path, video) is False
    assert not (tmp_path / ".gitignore").exists()


def test_large_video_ignore_is_idempotent(recorder, tmp_path):
    video = tmp_path / "demo.webm"
    with video.open("wb") as stream:
        stream.truncate(50_000_001)
    (tmp_path / ".gitignore").write_text("data/\n", encoding="utf-8")
    assert recorder.ignore_large_video(tmp_path, video) is True
    assert recorder.ignore_large_video(tmp_path, video) is True
    assert (tmp_path / ".gitignore").read_text(encoding="utf-8") == "data/\n/demo.webm\n"


def test_stop_only_owned_windows_process_tree(recorder, monkeypatch):
    server = Mock(pid=1234)
    server.poll.return_value = None
    run = Mock()
    monkeypatch.setattr(recorder.sys, "platform", "win32")
    monkeypatch.setattr(recorder.subprocess, "run", run)
    recorder.stop_server(server)
    assert run.call_args.args[0] == ["taskkill", "/PID", "1234", "/T", "/F"]
    server.wait.assert_called_once_with(timeout=20)


def test_exited_server_is_not_killed(recorder, monkeypatch):
    server = Mock()
    server.poll.return_value = 0
    run = Mock()
    monkeypatch.setattr(recorder.subprocess, "run", run)
    recorder.stop_server(server)
    run.assert_not_called()


def test_startup_detects_process_exit(recorder):
    server = Mock()
    server.poll.return_value = 1
    with pytest.raises(RuntimeError, match="Application exited"):
        recorder.wait_for_server(server, "http://127.0.0.1:7860", 1)
