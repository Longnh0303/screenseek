"""Trợ lý hội thoại có tool chặt chẽ và trạng thái riêng cho từng phiên."""

import base64
from collections import Counter
from datetime import datetime
import io
import json
import logging
import os
from pathlib import Path
import re
import time
from typing import Any, Literal

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError, pydantic_function_tool
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from screenseek.search import SearchEngine

LOGGER = logging.getLogger(__name__)


class ToolArguments(BaseModel):
    """Từ chối trường thừa và không ép kiểu tham số từ model."""

    model_config = ConfigDict(extra="forbid", strict=True)


class SearchArguments(ToolArguments):
    """Tham số tìm kiếm có mặc định và giới hạn số kết quả."""

    query: str = Field(min_length=1, max_length=1000, description="Short English UI description")
    k: int = Field(default=5, ge=1, le=10)
    mode: Literal["hybrid", "rrf", "bm25", "clip"] = "hybrid"
    category: str | None = None
    app: str | None = None


class ImageArguments(ToolArguments):
    """Số lượng kết quả ảnh trong phiên."""

    k: int = Field(default=5, ge=1, le=10)


class DetailArguments(ToolArguments):
    """ID thực của màn hình đã có trong kết quả gần nhất."""

    screen_id: int


class CompareArguments(ToolArguments):
    """Hai hoặc ba ID thực cần so sánh song song."""

    screen_ids: list[int] = Field(min_length=2, max_length=3)


class CategoryArguments(ToolArguments):
    """Tool liệt kê category không có tham số."""


TOOL_MODELS = {
    "search_screens": (SearchArguments, "Find mobile UI screenshots using a short English UI description. Returns ranked candidates, not guaranteed exact matches."),
    "search_by_image": (ImageArguments, "Find screenshots visually similar to the image attached in this session. Requires an uploaded image."),
    "get_screen_detail": (DetailArguments, "Read grounded metadata and components for an actual screen ID from last_results. Never pass an ordinal."),
    "compare_screens": (CompareArguments, "Compare two or three actual screen IDs from last_results, preserving their order. Never pass ordinals."),
    "list_categories": (CategoryArguments, "List valid category names and the number of screenshots in each category."),
}


def new_session() -> dict[str, Any]:
    """Tạo trạng thái mới, không dùng chung lịch sử hoặc ảnh giữa người dùng."""
    return {"messages": [], "last_results": [], "image": None}


class Assistant:
    """Dispatch tool độc lập với OpenAI để kiểm thử bằng client giả lập."""

    def __init__(self, engine: SearchEngine, client: Any = None) -> None:
        """Nạp prompt từ tệp và không yêu cầu key để dùng tab tìm kiếm."""
        self.engine = engine
        self.config = engine.config
        self.settings = self.config["assistant"]
        self.root = self.config["paths"]["project_root"]
        self.prompt = (self.root / self.settings["prompt_path"]).read_text(encoding="utf-8")
        self.categories = dict(sorted(Counter(row["category"] for row in engine.rows if row["category"]).items()))
        self.tools = [pydantic_function_tool(model, name=name, description=description)
                      for name, (model, description) in TOOL_MODELS.items()]
        load_dotenv(self.root / ".env", override=False)
        self.client = client
        if client is None and os.environ.get("OPENAI_API_KEY"):
            self.client = OpenAI(timeout=self.settings["timeout_seconds"], max_retries=self.settings["max_retries"])

    def detail(self, screen_id: int) -> dict[str, Any]:
        """Chỉ trả dữ liệu gốc; bỏ Layout/Other và giới hạn ui_text."""
        row = self.engine.metadata[screen_id]
        return {"screen_id": screen_id, "captions": json.loads(row["captions_json"]),
                "app": row["app_package"], "play_store_name": row["play_store_name"],
                "category": row["category"], "cluster_id": row.get("cluster_id"),
                "cluster_name": self.engine.cluster_names.get(row.get("cluster_id"), "Chưa phân cụm"),
                "ui_text": row["ui_text"][:800],
                "components": {name: count for name, count in json.loads(row["components_json"]).items() if name not in ("Layout", "Other")},
                "n_components": row["n_components"]}

    def dispatch(self, session: dict[str, Any], name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Kiểm tra schema, category và quyền truy cập ID trước khi gọi engine."""
        if name not in TOOL_MODELS:
            return {"error": "Tool không hợp lệ."}
        try:
            parsed = TOOL_MODELS[name][0].model_validate(arguments)
            if name == "list_categories":
                return {"categories": [{"category": category, "count": count} for category, count in self.categories.items()]}
            if name in ("get_screen_detail", "compare_screens"):
                screen_ids = [parsed.screen_id] if name == "get_screen_detail" else parsed.screen_ids
                if len(set(screen_ids)) != len(screen_ids) or any(screen_id not in session["last_results"] for screen_id in screen_ids):
                    return {"error": "screen_id phải thuộc last_results; dùng ID thực, không dùng số thứ tự."}
                return {"screens": [dict(self.detail(screen_id), rank=session["last_results"].index(screen_id) + 1) for screen_id in screen_ids]}
            if name == "search_by_image":
                if session.get("image") is None:
                    return {"error": "Chưa có ảnh trong phiên. Vui lòng tải ảnh trước khi tìm bằng ảnh."}
                screens = self.engine.search_image(session["image"], k=parsed.k)
            else:
                if parsed.category is not None and parsed.category not in self.categories:
                    return {"error": "Category không hợp lệ.", "valid_categories": list(self.categories)}
                if not parsed.query.strip():
                    return {"error": "Truy vấn không được để trống."}
                screens = self.engine.search_text(**parsed.model_dump())
            session["last_results"] = [screen["screen_id"] for screen in screens]
            return {"screens": [dict({key: value for key, value in screen.items() if key != "image_path"},
                                     rank=rank, ui_text=self.engine.metadata[screen["screen_id"]]["ui_text"][:400],
                                     components=self.detail(screen["screen_id"])["components"])
                                for rank, screen in enumerate(screens, 1)]}
        except (ValidationError, ValueError, KeyError, TypeError):
            return {"error": "Tham số không hợp lệ: k từ 1–10, category hợp lệ, ID phải có trong kết quả gần nhất."}

    def _image_content(self, image: Image.Image | str | Path) -> tuple[Image.Image, dict[str, Any]]:
        """Giữ bản ảnh RGB trong phiên và gửi bản thu nhỏ base64 cho model."""
        if isinstance(image, (str, Path)):
            with Image.open(image) as opened:
                stored = opened.convert("RGB")
        else:
            stored = image.convert("RGB")
        preview = stored.copy()
        preview.thumbnail((1024, 1024))
        buffer = io.BytesIO()
        preview.save(buffer, format="JPEG", quality=85)
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        return stored, {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}", "detail": "low"}}

    def chat(self, session: dict[str, Any], text: str, image: Image.Image | str | Path | None = None) -> dict[str, Any]:
        """Chạy tối đa bốn vòng tool rồi một lượt tổng hợp không được gọi tool."""
        started = time.perf_counter()
        calls: list[dict[str, Any]] = []
        screens: list[dict[str, Any]] = []
        usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        answer = ""
        error = None
        history = list(session.get("messages", []))
        try:
            if self.client is None:
                raise RuntimeError("missing_api_key")
            content: Any = text
            if image is not None:
                session["image"], image_part = self._image_content(image)
                content = [{"type": "text", "text": text or "Tìm giao diện tương tự ảnh này."}, image_part]
            context = {"last_results": [{"ordinal": rank, "screen_id": screen_id} for rank, screen_id in enumerate(session["last_results"], 1)],
                       "valid_categories": list(self.categories), "has_session_image": session.get("image") is not None}
            messages = [{"role": "system", "content": self.prompt},
                        {"role": "system", "content": json.dumps(context, ensure_ascii=False)},
                        *history, {"role": "user", "content": content}]
            for round_index in range(self.settings["max_tool_rounds"] + 1):
                response = self.client.chat.completions.create(
                    model=self.settings["model"], temperature=self.settings["temperature"],
                    messages=messages, tools=self.tools, parallel_tool_calls=False,
                    tool_choice="none" if round_index == self.settings["max_tool_rounds"] else "auto",
                    max_completion_tokens=self.settings["max_completion_tokens"],
                )
                if response.usage:
                    for key in usage:
                        usage[key] += getattr(response.usage, key, 0) or 0
                message = response.choices[0].message
                tool_calls = message.tool_calls or []
                if not tool_calls:
                    answer = self._finalize_answer(message.content or "Tôi chưa có đủ dữ liệu để trả lời. Bạn hãy mô tả lại giao diện cần tìm.", screens)
                    messages.append({"role": "assistant", "content": answer})
                    break
                if round_index == self.settings["max_tool_rounds"]:
                    answer = "Đã đạt giới hạn gọi công cụ. Vui lòng thu hẹp yêu cầu."
                    messages.append({"role": "assistant", "content": answer})
                    break
                messages.append({"role": "assistant", "content": message.content,
                                 "tool_calls": [{"id": call.id, "type": "function", "function": {"name": call.function.name, "arguments": call.function.arguments}} for call in tool_calls]})
                for call in tool_calls:
                    before = list(session["last_results"])
                    try:
                        arguments = json.loads(call.function.arguments)
                        result = self.dispatch(session, call.function.name, arguments)
                    except (json.JSONDecodeError, TypeError):
                        arguments = call.function.arguments
                        result = {"error": "Tham số tool phải là đối tượng JSON."}
                    calls.append({"name": call.function.name, "arguments": arguments, "result": result,
                                  "last_results_before": before, "valid": "error" not in result})
                    for screen in result.get("screens", []):
                        if screen["screen_id"] not in [item["screen_id"] for item in screens]:
                            screens.append(screen)
                    messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, ensure_ascii=False)})
            session["messages"] = messages[2:]
        except (OpenAIError, RuntimeError, OSError, ValueError) as exception:
            error = type(exception).__name__
            LOGGER.warning("Assistant turn failed: %s", error)
            answer = ("Chưa cấu hình OPENAI_API_KEY. Bạn vẫn có thể dùng hai tab tìm kiếm."
                      if self.client is None else "Dịch vụ trợ lý đang gián đoạn hoặc ảnh không hợp lệ. Bạn thử lại sau; hai tab tìm kiếm vẫn hoạt động.")
            session["messages"] = [*history, {"role": "user", "content": text}, {"role": "assistant", "content": answer}]
        result = {"answer": answer, "screens": screens, "tool_calls": calls, "usage": usage,
                  "latency_ms": (time.perf_counter() - started) * 1000, "error": error}
        result["estimated_cost_usd"] = (usage["prompt_tokens"] * self.settings["input_usd_per_million"] + usage["completion_tokens"] * self.settings["output_usd_per_million"]) / 1_000_000
        self._log(result)
        return result

    def _finalize_answer(self, answer: str, screens: list[dict[str, Any]]) -> str:
        """Không render ảnh do model tự chèn và luôn cung cấp tham chiếu ID thật."""
        answer = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", answer)
        missing = [f"[#{screen['screen_id']}]" for screen in screens if f"[#{screen['screen_id']}]" not in answer]
        if missing:
            answer = answer.rstrip() + "\n\nMàn hình tham chiếu: " + ", ".join(missing) + "."
        return answer

    def _log(self, result: dict[str, Any]) -> None:
        """Ghi số liệu mỗi lượt, không ghi key hoặc ảnh base64 vào log."""
        now = datetime.now().astimezone()
        record = {"time": now.isoformat(), "model": self.settings["model"],
                  "tools": [{"name": call["name"], "arguments": call["arguments"], "valid": call["valid"]} for call in result["tool_calls"]],
                  **{key: result[key] for key in ("latency_ms", "usage", "estimated_cost_usd", "error")}}
        try:
            directory = self.root / self.settings["log_directory"]
            directory.mkdir(parents=True, exist_ok=True)
            with (directory / f"chat_{now:%Y%m%d}.jsonl").open("a", encoding="utf-8") as logfile:
                logfile.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError:
            LOGGER.warning("Unable to write assistant telemetry")
