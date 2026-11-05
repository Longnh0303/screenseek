"""Kiểm thử trợ lý không dùng mạng, key thật, model hoặc dữ liệu đầy đủ."""

from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from openai import OpenAIError
from PIL import Image
import pytest

from screenseek.chatbot import Assistant, new_session
from screenseek.config import load_config


class FakeClient:
    """Client xác định trước chuỗi phản hồi và ghi request để đối chiếu."""

    def __init__(self, responses: list[Any]) -> None:
        """Khởi tạo namespace giống OpenAI SDK."""
        self.responses = iter(responses)
        self.requests: list[dict[str, Any]] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs: Any) -> Any:
        """Trả phản hồi giả hoặc ném lỗi API theo kịch bản."""
        self.requests.append(deepcopy(kwargs))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


def response(name: str | None = None, arguments: Any = None, answer: str = "Dữ liệu [#20].") -> Any:
    """Dựng response tối thiểu tương thích với vòng lặp tool."""
    calls = [SimpleNamespace(id="call_1", function=SimpleNamespace(name=name, arguments=json.dumps(arguments)))] if name else []
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(tool_calls=calls, content=None if name else answer))],
                           usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15))


@pytest.fixture
def assistant(tmp_path: Path) -> Assistant:
    """Engine giả có ba ID khác hẳn số thứ tự để phát hiện nhầm lẫn."""
    config = load_config(Path(__file__).resolve().parents[1] / "configs/config.yaml")
    config["assistant"]["log_directory"] = str(tmp_path / "logs")
    example_path = tmp_path / "example.jpg"
    Image.new("RGB", (10, 20)).save(example_path)
    rows = [{"screen_id": screen_id, "app_package": "example.app", "play_store_name": "Example", "category": "Shopping",
             "cluster_id": 1, "captions_json": json.dumps(["login"] * 5), "ui_text": "Google " * 200,
             "split": "test", "image_path": str(example_path), "caption_main": "login",
             "components_json": json.dumps({"Layout": 5, "Other": 1, "Button": 2}), "n_components": 8}
            for screen_id in (10, 20, 30)]
    engine = SimpleNamespace(config=config, rows=rows, metadata={row["screen_id"]: row for row in rows}, cluster_names={1: "Chào mừng"},
                             search_text=lambda **kwargs: [{"screen_id": screen_id, "score": 1.0} for screen_id in (10, 20, 30)][:kwargs["k"]],
                             search_image=lambda image, k: [{"screen_id": 20}][:k])
    return Assistant(engine, FakeClient([]))


def test_dispatch_and_detail(assistant: Assistant) -> None:
    """Tìm kiếm cập nhật thứ tự, chi tiết bỏ Layout/Other và cắt văn bản."""
    session = new_session()
    result = assistant.dispatch(session, "search_screens", {"query": "login screen"})
    assert session["last_results"] == [10, 20, 30]
    assert [screen["rank"] for screen in result["screens"]] == [1, 2, 3]
    assert all("image_path" not in screen for screen in result["screens"])
    assert all(screen["components"] == {"Button": 2} for screen in result["screens"])
    detail = assistant.dispatch(session, "get_screen_detail", {"screen_id": 20})["screens"][0]
    assert detail["rank"] == 2 and len(detail["ui_text"]) == 800
    assert detail["components"] == {"Button": 2}
    assert assistant.dispatch(session, "list_categories", {})["categories"] == [{"category": "Shopping", "count": 3}]
    compare = assistant.dispatch(session, "compare_screens", {"screen_ids": [10, 30]})
    assert [screen["rank"] for screen in compare["screens"]] == [1, 3]


@pytest.mark.parametrize("name,arguments", [
    ("search_screens", {"query": "login", "k": 0}), ("search_screens", {"query": "login", "k": 11}),
    ("search_screens", {"query": "login", "k": "5"}), ("search_screens", {"query": " "}),
    ("search_screens", {"query": "login", "category": "Invalid"}), ("search_screens", {"query": "login", "extra": True}),
    ("get_screen_detail", {"screen_id": 2}), ("compare_screens", {"screen_ids": [10, 10]}),
    ("compare_screens", {"screen_ids": [10]}), ("unknown", {}), ("search_by_image", {}),
])
def test_invalid_arguments(assistant: Assistant, name: str, arguments: dict[str, Any]) -> None:
    """Tham số sai, ID ngoài phiên và thiếu ảnh phải trả lỗi rõ ràng."""
    session = new_session()
    session["last_results"] = [10, 20, 30]
    assert "error" in assistant.dispatch(session, name, arguments)


def test_ordinal_context_and_followup(assistant: Assistant) -> None:
    """Thứ hai được ánh xạ thành ID 20, không phải ID 2; giữ thứ tự tìm."""
    client = FakeClient([response("get_screen_detail", {"screen_id": 20}), response()])
    assistant.client = client
    session = new_session()
    session["last_results"] = [10, 20, 30]
    result = assistant.chat(session, "Màn hình thứ 2 có gì?")
    context = json.loads(client.requests[0]["messages"][1]["content"])
    assert context["last_results"][1] == {"ordinal": 2, "screen_id": 20}
    assert result["screens"][0]["screen_id"] == 20
    assert session["last_results"] == [10, 20, 30]
    assert result["usage"]["total_tokens"] == 30
    assistant.client = FakeClient([response("compare_screens", {"screen_ids": [10, 30]}), response()])
    result = assistant.chat(session, "So sánh 1 và 3")
    assert [screen["screen_id"] for screen in result["screens"]] == [10, 30]


def test_image_persistence_and_base64(assistant: Assistant) -> None:
    """Ảnh được gửi detail low và có thể tái sử dụng trong lượt kế tiếp."""
    client = FakeClient([response("search_by_image", {}), response()])
    assistant.client = client
    session = new_session()
    result = assistant.chat(session, "Tìm ảnh tương tự", Image.new("RGB", (10, 20)))
    assert result["screens"][0]["screen_id"] == 20
    image_part = client.requests[0]["messages"][-1]["content"][1]["image_url"]
    assert image_part["detail"] == "low" and image_part["url"].startswith("data:image/jpeg;base64,")
    assert assistant.dispatch(session, "search_by_image", {})["screens"]
    assert new_session()["image"] is None


def test_session_state_and_gallery_ordinals_are_isolated(assistant: Assistant) -> None:
    """Phiên mới không thừa hưởng ID; gallery chi tiết giữ hạng của lượt tìm."""
    from screenseek.app import gallery_items
    first = new_session()
    second = new_session()
    first["last_results"] = [10, 20, 30]
    assert "error" in assistant.dispatch(second, "get_screen_detail", {"screen_id": 20})
    screens = assistant.dispatch(first, "get_screen_detail", {"screen_id": 20})["screens"]
    assert gallery_items(assistant.engine, screens)[0][1].startswith("#2 ·")


def test_api_error_and_missing_key(assistant: Assistant) -> None:
    """Lỗi API và thiếu key không thoát ứng dụng hoặc làm rò rỉ lỗi thô."""
    assistant.client = FakeClient([OpenAIError("secret internal failure")])
    result = assistant.chat(new_session(), "Tìm login")
    assert result["error"] == "OpenAIError" and "secret" not in result["answer"]
    assistant.client = None
    assert "OPENAI_API_KEY" in assistant.chat(new_session(), "Tìm login")["answer"]


def test_tool_limit_and_strict_schema(assistant: Assistant) -> None:
    """Tối đa bốn vòng dispatch, lượt tổng hợp dùng tool_choice none."""
    client = FakeClient([response("list_categories", {}) for _ in range(5)])
    assistant.client = client
    result = assistant.chat(new_session(), "Liệt kê danh mục")
    assert len(result["tool_calls"]) == 4
    assert client.requests[-1]["tool_choice"] == "none"
    for tool in assistant.tools:
        function = tool["function"]
        assert function["strict"] and function["parameters"]["additionalProperties"] is False
        assert set(function["parameters"]["required"]) == set(function["parameters"]["properties"])


def test_malformed_json_recovers(assistant: Assistant) -> None:
    """JSON lỗi được trả cho model như lỗi tool, không làm hỏng hội thoại."""
    malformed = response("search_screens", {})
    malformed.choices[0].message.tool_calls[0].function.arguments = "{bad json"
    assistant.client = FakeClient([malformed, response()])
    result = assistant.chat(new_session(), "Tìm màn hình")
    assert not result["tool_calls"][0]["valid"] and result["error"] is None


def test_app_builds_four_tabs(assistant: Assistant) -> None:
    """Xây app bằng dependency thật để phát hiện thay đổi API Gradio."""
    from screenseek.app import create_app
    assistant.engine.model_name = "l14_pad"
    assistant.engine.alpha = 0.6
    demo = create_app(assistant.engine, assistant)
    config = demo.get_config_file()
    labels = [component["props"].get("label") for component in config["components"] if component["type"] == "tabitem"]
    assert labels == ["Tìm bằng văn bản", "Tìm bằng ảnh", "Trợ lý", "Giới thiệu"]
    demo.close()


def test_citations_and_no_generated_images(assistant: Assistant) -> None:
    """Gỡ ảnh model tự tạo và bổ sung citation khi model bỏ sót định dạng."""
    answer = assistant._finalize_answer("Kết quả ![ảnh](file:///local/path.jpg)", [{"screen_id": 10}, {"screen_id": 20}])
    assert "![" not in answer and "file:///" not in answer
    assert "[#10]" in answer and "[#20]" in answer
