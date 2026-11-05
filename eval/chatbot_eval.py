"""Đánh giá 20 hội thoại thật, lưu số liệu và transcript để chấm định tính."""

import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
import logging
from pathlib import Path
import re
import sys
from typing import Any

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.artifacts import markdown_table, write_json
from screenseek.chatbot import Assistant, new_session
from screenseek.search import get_engine

LOGGER = logging.getLogger(__name__)


def grounding_check(answer: str, calls: list[dict[str, Any]], vocabulary: set[str]) -> dict[str, Any]:
    """Đối chiếu tên class component được nhắc với hợp dữ liệu tool chi tiết."""
    relevant = [call for call in calls if call["name"] in ("get_screen_detail", "compare_screens")]
    if not relevant:
        return {"applicable": False, "valid": None, "mentioned": [], "unsupported": []}
    available = {name for call in relevant for screen in call["result"].get("screens", []) for name in screen.get("components", {})}
    mentioned = {name for name in vocabulary if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", answer, re.IGNORECASE)}
    unsupported = sorted(mentioned - available)
    return {"applicable": True, "valid": not unsupported, "mentioned": sorted(mentioned), "unsupported": unsupported,
            "available": sorted(available)}


def validate_calls(calls: list[dict[str, Any]], categories: dict[str, int]) -> bool:
    """Chấm độc lập giới hạn k/category/ID tại thời điểm trước mỗi tool."""
    for call in calls:
        arguments = call["arguments"]
        if not isinstance(arguments, dict) or not call["valid"]:
            return False
        if call["name"] in ("search_screens", "search_by_image"):
            count = arguments.get("k", 5)
            if type(count) is not int or not 1 <= count <= 10:
                return False
        if call["name"] == "search_screens" and arguments.get("category") is not None and arguments["category"] not in categories:
            return False
        ids = ([arguments.get("screen_id")] if call["name"] == "get_screen_detail" else
               arguments.get("screen_ids", []) if call["name"] == "compare_screens" else [])
        if any(screen_id not in call["last_results_before"] for screen_id in ids):
            return False
    return True


def evaluate(assistant: Assistant, cases: list[dict[str, Any]], output: Path, report: Path) -> dict[str, Any]:
    """Mỗi kịch bản có phiên mới; chấm theo lượt và theo toàn kịch bản."""
    test_rows = [row for row in assistant.engine.rows if row["split"] == "test"]
    vocabulary = {name for row in assistant.engine.rows for name in json.loads(row["components_json"])}
    transcripts = []
    for case in cases:
        session = new_session()
        turns = []
        for turn in case["turns"]:
            previous = list(session["last_results"])
            image = None
            if "image_test_index" in turn:
                image = assistant.root / test_rows[turn["image_test_index"]]["image_path"]
            result = assistant.chat(session, turn["text"], image)
            actual_tools = sorted({call["name"] for call in result["tool_calls"]})
            expected_tools = sorted(set(turn["expected_tools"]))
            ordinal_match = None
            if "expected_ordinals" in turn:
                expected_ids = [previous[index - 1] for index in turn["expected_ordinals"] if len(previous) >= index]
                actual_ids = [screen_id for call in result["tool_calls"] if isinstance(call["arguments"], dict) for screen_id in
                              ([call["arguments"].get("screen_id")] if call["name"] == "get_screen_detail" else
                               call["arguments"].get("screen_ids", []) if call["name"] == "compare_screens" else [])
                              ]
                ordinal_match = actual_ids == expected_ids and len(expected_ids) == len(turn["expected_ordinals"])
            category_match = None
            if "expected_category" in turn:
                category_match = any(call["name"] == "search_screens" and isinstance(call["arguments"], dict) and call["arguments"].get("category") == turn["expected_category"] for call in result["tool_calls"])
            cited_ids = {int(value) for value in re.findall(r"\[#(\d+)\]", result["answer"])}
            available_ids = {screen["screen_id"] for screen in result["screens"]}
            citation_valid = cited_ids <= available_ids and (bool(cited_ids) if available_ids else True)
            turns.append({"user": turn["text"], "image": str(image.relative_to(assistant.root)) if image else None,
                          "expected_tools": expected_tools, "actual_tools": actual_tools,
                          "tool_correct": actual_tools == expected_tools and result["error"] is None,
                          "parameters_valid": validate_calls(result["tool_calls"], assistant.categories) and result["error"] is None,
                          "ordinal_match": ordinal_match, "category_match": category_match, "citation_valid": citation_valid,
                          "grounding": grounding_check(result["answer"], result["tool_calls"], vocabulary), **result})
            LOGGER.info("Case %s turn %d: tools=%s error=%s", case["id"], len(turns), actual_tools, result["error"])
        transcripts.append({"id": case["id"], "group": case["group"], "turns": turns})
        write_json(output, {"status": "running", "transcripts": transcripts})
    turns = [turn for transcript in transcripts for turn in transcript["turns"]]
    grounded = [turn for turn in turns if turn["grounding"]["applicable"]]
    called = [turn for turn in turns if turn["tool_calls"]]
    ordinal = [turn for turn in turns if turn["ordinal_match"] is not None]
    latencies = [turn["latency_ms"] for turn in turns]
    summary = {"scenarios": len(cases), "turns": len(turns),
               "tool_accuracy": float(np.mean([turn["tool_correct"] for turn in turns])),
               "scenario_tool_accuracy": float(np.mean([all(turn["tool_correct"] for turn in transcript["turns"]) for transcript in transcripts])),
               "parameter_validity": float(np.mean([turn["parameters_valid"] for turn in turns])),
               "parameter_validity_called_turns": float(np.mean([turn["parameters_valid"] for turn in called])) if called else None,
               "grounding_accuracy": float(np.mean([turn["grounding"]["valid"] for turn in grounded])) if grounded else None,
               "grounding_turns": len(grounded), "ordinal_accuracy": float(np.mean([turn["ordinal_match"] for turn in ordinal])) if ordinal else None,
               "citation_validity": float(np.mean([turn["citation_valid"] for turn in turns])),
               "latency_p50_ms": float(np.percentile(latencies, 50)), "latency_p95_ms": float(np.percentile(latencies, 95)),
               "mean_tokens": float(np.mean([turn["usage"]["total_tokens"] for turn in turns])),
               "total_tokens": sum(turn["usage"]["total_tokens"] for turn in turns),
               "estimated_cost_usd": sum(turn["estimated_cost_usd"] for turn in turns),
               "api_errors": sum(turn["error"] is not None for turn in turns)}
    result = {"status": "complete", "time": datetime.now().astimezone().isoformat(), "model": assistant.settings["model"],
              "prompt_sha256": hashlib.sha256(assistant.prompt.encode("utf-8")).hexdigest(),
              "pricing_assumption": {key: assistant.settings[key] for key in ("input_usd_per_million", "output_usd_per_million")},
              "groups": dict(Counter(case["group"] for case in cases)), "summary": summary, "transcripts": transcripts}
    write_json(output, result)
    lines = ["# Đánh giá trợ lý ScreenSeek", "", f"Chạy API thật `{result['model']}`, temperature={assistant.settings['temperature']}; seed dữ liệu=42.", "",
             markdown_table(["Chỉ số", "Giá trị"], [[key, f"{value:.6f}" if isinstance(value, float) else value] for key, value in summary.items()]), "",
             "## Giao thức và giới hạn", "",
             "20 kịch bản, mỗi kịch bản tạo phiên mới; hội thoại nhiều lượt giữ thứ tự kết quả ban đầu. Tool đúng khi tập tên tool bằng tập kỳ vọng; lỗi API tính là không đạt.",
             "Tham số kiểm tra độc lập k/category/ID thuộc last_results trước tool; không gọi tool là hợp lệ theo quy ước rỗng. Báo riêng tỷ lệ trên lượt thực sự gọi tool.",
             "Bám sát tự động kiểm tra tên class component (không phân biệt hoa thường) với hợp components từ tool chi tiết/so sánh. Không thay thế chấm ngữ nghĩa tiếng Việt hay kiểm tra số lượng/đúng từng màn hình; cần đọc transcript.",
             "Chi phí là ước tính theo đơn giá trong config, không phải hóa đơn; không tính ưu đãi cache hoặc thuế. Latency gồm mạng, model và tool, không gồm warm-up.", "", "## Transcript đầy đủ"]
    for transcript in transcripts:
        lines.extend(["", f"### {transcript['id']} · {transcript['group']}"])
        for index, turn in enumerate(transcript["turns"], 1):
            lines.extend(["", f"**Lượt {index} — Người dùng:** {turn['user']}"])
            if turn["image"]:
                lines.append(f"Ảnh test: `{turn['image']}`.")
            lines.extend([f"**Tool kỳ vọng / thực tế:** {turn['expected_tools']} / {turn['actual_tools']}",
                          f"**Tham số:** `{json.dumps([{'tool': call['name'], 'args': call['arguments']} for call in turn['tool_calls']], ensure_ascii=False)}`",
                          f"**Kiểm tra:** tool={turn['tool_correct']}; tham số={turn['parameters_valid']}; thứ tự={turn['ordinal_match']}; category={turn['category_match']}; bám sát={turn['grounding']['valid']}; lỗi={turn['error']}.",
                          f"**Trợ lý:**\n\n{turn['answer']}",
                          f"\n{turn['latency_ms']:.0f} ms · {turn['usage']['total_tokens']} token · ${turn['estimated_cost_usd']:.6f}"])
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return result


def main() -> None:
    """Đọc YAML kịch bản và chạy đánh giá với cấu hình dự án."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "configs/config.yaml")
    parser.add_argument("--cases", type=Path, default=Path(__file__).with_name("chatbot_cases.yaml"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    engine = get_engine(args.config)
    cases = yaml.safe_load(args.cases.read_text(encoding="utf-8"))["cases"]
    result = evaluate(Assistant(engine), cases, engine.config["paths"]["evaluation"] / "chatbot_eval.json", engine.config["paths"]["project_root"] / "docs/chatbot_eval.md")
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
