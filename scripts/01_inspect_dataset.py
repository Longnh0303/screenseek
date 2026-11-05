"""Kiểm tra mẫu thực bằng streaming và dừng khi view hierarchy thiếu hoặc rỗng."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from screenseek.config import configure_hf_cache, load_config

LOGGER = logging.getLogger(__name__)


def value_type(value: Any) -> str:
    """Mô tả giá trị Python quan sát được, gồm kiểu phần tử trong danh sách."""
    if isinstance(value, list):
        types = sorted({type(item).__name__ for item in value})
        return f"list[{', '.join(types)}]"
    return f"{type(value).__module__}.{type(value).__name__}"


def hierarchy_details(value: Any) -> dict[str, Any]:
    """Mô tả cấu trúc view hierarchy thực, không tự tạo nội dung còn thiếu."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return {"status": "empty"}
    try:
        hierarchy = json.loads(value) if isinstance(value, str) else value
    except (json.JSONDecodeError, TypeError, RecursionError) as error:
        return {"status": "malformed", "error": str(error)}
    if not hierarchy:
        return {"status": "empty"}
    node_keys: Counter[str] = Counter()
    pending = [hierarchy]
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            if "class" in item or "children" in item:
                node_keys.update(item.keys())
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return {
        "status": "present",
        "json_type": type(hierarchy).__name__,
        "top_level_keys": list(hierarchy) if isinstance(hierarchy, dict) else [],
        "node_keys": dict(node_keys),
    }


def inspect(config: dict[str, Any]) -> dict[str, Any]:
    """Stream các split đã cấu hình và thu thập bằng chứng schema, ảnh, view hierarchy."""
    configure_hf_cache(config)
    from datasets import load_dataset
    from huggingface_hub import HfApi

    dataset_config = config["dataset"]
    dataset_info = HfApi().dataset_info(
        dataset_config["name"], revision=dataset_config["revision"]
    )
    evidence: dict[str, Any] = {
        "inspected_at": datetime.now(timezone.utc).isoformat(),
        "requested_dataset": dataset_config["name"],
        "resolved_dataset": dataset_info.id,
        "revision": dataset_info.sha,
        "splits": {},
        "stop_reasons": [],
    }
    for split in dataset_config["splits"]:
        LOGGER.info("Streaming %s", split)
        dataset = load_dataset(
            dataset_config["name"],
            revision=dataset_config["revision"],
            split=split,
            streaming=True,
            cache_dir=str(config["paths"]["datasets_cache"]),
        )
        split_info = dataset.info.splits.get(split) if dataset.info.splits else None
        samples = []
        observed_types: dict[str, set[str]] = {}
        for row in dataset.take(dataset_config["inspection_samples_per_split"]):
            for name, value in row.items():
                observed_types.setdefault(name, set()).add(value_type(value))
            details = (
                hierarchy_details(row["view_hierarchy"])
                if "view_hierarchy" in row
                else {"status": "missing"}
            )
            images = {
                name: {"size": list(value.size), "mode": value.mode}
                for name, value in row.items()
                if hasattr(value, "size") and hasattr(value, "mode")
            }
            samples.append({
                "screen_id": row.get("screenId"),
                "field_names": list(row),
                "hierarchy": details,
                "view_hierarchy": row.get("view_hierarchy"),
                "images": images,
                "captions_count": len(row.get("captions") or []),
            })
            if details["status"] in ("missing", "empty"):
                evidence["stop_reasons"].append(
                    f"{split} screenId={row.get('screenId')}: "
                    f"view_hierarchy is {details['status']}"
                )
        if not samples:
            evidence["stop_reasons"].append(f"{split}: no rows available to verify")
        evidence["splits"][split] = {
            "metadata_row_count": split_info.num_examples if split_info else None,
            "features": dataset.features.to_dict() if dataset.features else None,
            "observed_types": {
                name: sorted(types) for name, types in observed_types.items()
            },
            "samples": samples,
        }
    evidence["status"] = "STOP" if evidence["stop_reasons"] else "PASS"
    return evidence


def write_findings(config: dict[str, Any], evidence: dict[str, Any]) -> None:
    """Lưu kết quả quan sát cho máy đọc và tài liệu kiểm tra cho người đọc."""
    evidence_path = config["paths"]["inspection_evidence"]
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    status_labels = {
        "present": "có dữ liệu", "empty": "rỗng",
        "missing": "thiếu", "malformed": "sai định dạng",
    }
    lines = [
        "# Kiểm tra dataset", "",
        f"- Thời điểm kiểm tra: {evidence['inspected_at']}",
        f"- Dataset yêu cầu: `{evidence['requested_dataset']}`",
        f"- Dataset Hugging Face sau chuyển hướng: `{evidence['resolved_dataset']}`",
        f"- Revision đã ghim: `{evidence['revision']}`",
        f"- Kết quả: **{evidence['status']}**", "",
        "Số bản ghi dưới đây lấy từ metadata dataset, không phải kết quả quét toàn bộ dataset.", "",
    ]
    for split, split_data in evidence["splits"].items():
        lines.extend([
            f"## {split}", "",
            f"- Số bản ghi theo metadata: {split_data['metadata_row_count']}",
            f"- Số bản ghi đã stream: {len(split_data['samples'])}", "",
            "| Tên trường chính xác | Feature trong dataset | Kiểu Python quan sát được |",
            "| --- | --- | --- |",
        ])
        for name, types in split_data["observed_types"].items():
            feature = json.dumps((split_data["features"] or {}).get(name))
            lines.append(f"| `{name}` | `{feature}` | `{', '.join(types)}` |")
        lines.extend(["", "### Các bản ghi thực đã lấy mẫu", ""])
        for sample in split_data["samples"]:
            lines.extend([
                f"- screenId `{sample['screen_id']}`: "
                f"{sample['captions_count']} caption; "
                f"view_hierarchy **{status_labels[sample['hierarchy']['status']]}**; "
                f"ảnh: `{json.dumps(sample['images'])}`.",
                f"  - Cấu trúc view hierarchy: `{json.dumps(sample['hierarchy'])}`.",
            ])
            if sample["hierarchy"]["status"] == "empty":
                lines.append(
                    "  - Giá trị view hierarchy chính xác: "
                    f"`{json.dumps(sample['view_hierarchy'])}`. "
                    "Không có khóa cấp cao nhất hoặc khóa node để kiểm tra."
                )
        lines.append("")
    if evidence["stop_reasons"]:
        lines.extend(["## Điều kiện STOP bắt buộc", ""])
        lines.extend(
            "- " + reason.replace("view_hierarchy is missing", "thiếu view_hierarchy")
            .replace("view_hierarchy is empty", "view_hierarchy rỗng")
            .replace("no rows available to verify", "không có bản ghi để kiểm tra")
            for reason in evidence["stop_reasons"]
        )
        lines.extend([
            "", "Theo bước 2 của Phase 1, dừng tại đây. Không được tiếp tục tạo parser,",
            "toàn bộ dataset, database, EDA hoặc dùng nguồn view hierarchy thay thế.",
        ])
    report_path = config["paths"]["inspection_report"]
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    """Chạy kiểm tra và trả mã thoát 2 khi thiếu dữ liệu bắt buộc."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path,
        default=Path(__file__).resolve().parents[1] / "configs" / "config.yaml",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    config = load_config(args.config)
    evidence = inspect(config)
    write_findings(config, evidence)
    LOGGER.info("Inspection result: %s", evidence["status"])
    if evidence["status"] == "STOP":
        for reason in evidence["stop_reasons"]:
            LOGGER.error("STOP: %s", reason)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
