"""Chuẩn bị ảnh chụp và ghi vào SQLite từ dữ liệu Hugging Face đã kiểm tra."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from io import BytesIO
import json
import logging
from pathlib import Path
from typing import Any

from PIL import Image
from tqdm import tqdm

from screenseek.config import configure_hf_cache
from screenseek.db import ScreenDatabase, ScreenRecord
from screenseek.vh_parser import ViewHierarchyParser

LOGGER = logging.getLogger(__name__)


class DatasetStopError(RuntimeError):
    """Báo thiếu dữ liệu view hierarchy bắt buộc; không cho phép phương án thay thế."""


@dataclass(frozen=True)
class PreparedScreen:
    """Kết quả của một worker cùng bộ đếm ảnh và cảnh báo parser."""

    record: ScreenRecord
    parser_warnings: int
    images_saved: int
    images_skipped: int
    semantic_saved: int
    semantic_skipped: int


def open_image(value: Any) -> Image.Image:
    """Mở ảnh PIL đã giải mã hoặc giá trị datasets Image(decode=False)."""
    if isinstance(value, Image.Image):
        return value
    if isinstance(value, dict):
        if value.get("bytes") is not None:
            return Image.open(BytesIO(value["bytes"]))
        if value.get("path"):
            return Image.open(Path(value["path"]))
    raise ValueError("Image has neither decoded pixels, encoded bytes, nor a path")


def stored_path(path: Path, root: Path) -> str:
    """Ưu tiên đường dẫn tương đối theo dự án, cho phép lưu ngoài theo cấu hình."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def prepare_screen(row: dict[str, Any], split: str, config: dict[str, Any]) -> PreparedScreen:
    """Phân tích màn hình và lưu ảnh, không ghi lại tệp ảnh đã tồn tại."""
    screen_id = int(row["screenId"])
    raw_hierarchy = row.get("view_hierarchy")
    decoded_hierarchy = raw_hierarchy.strip() if isinstance(raw_hierarchy, str) else raw_hierarchy
    if isinstance(raw_hierarchy, str) and raw_hierarchy.strip():
        try:
            decoded_hierarchy = json.loads(raw_hierarchy)
        except (ValueError, RecursionError):
            pass
    if not decoded_hierarchy:
        raise DatasetStopError(
            f"STOP: {split} screenId={screen_id}: view_hierarchy is missing or empty"
        )
    parser = ViewHierarchyParser(config["parser"]["max_ui_text_chars"])
    parsed = parser.parse(decoded_hierarchy)
    image_path = config["paths"]["images"] / f"{screen_id}.jpg"
    image_existed = image_path.exists()
    if image_existed:
        with Image.open(image_path) as existing:
            width, height = existing.size
    else:
        with open_image(row["image"]) as original:
            longest_side = config["images"]["longest_side"]
            scale = longest_side / max(original.size)
            size = tuple(max(1, round(side * scale)) for side in original.size)
            resized = original.convert("RGB").resize(size, Image.Resampling.LANCZOS)
            temporary = image_path.with_suffix(".tmp")
            try:
                resized.save(temporary, format="JPEG", quality=config["images"]["jpeg_quality"])
                temporary.replace(image_path)
            finally:
                resized.close()
                temporary.unlink(missing_ok=True)
            width, height = size
    semantic_path = None
    semantic_existed = False
    if row.get("image_semantic") is not None:
        semantic_path = config["paths"]["images_semantic"] / f"{screen_id}.png"
        semantic_existed = semantic_path.exists()
        if not semantic_existed:
            with open_image(row["image_semantic"]) as semantic:
                temporary = semantic_path.with_suffix(".tmp")
                try:
                    semantic.save(temporary, format="PNG")
                    temporary.replace(semantic_path)
                finally:
                    temporary.unlink(missing_ok=True)
    captions = row["captions"]
    if not isinstance(captions, list) or not all(isinstance(item, str) for item in captions):
        raise ValueError(f"Invalid captions for screenId={screen_id}")
    root = config["paths"]["project_root"]
    record = ScreenRecord(
        screen_id=screen_id,
        split=split,
        app_package=row.get("app_package_name") or "",
        captions_json=json.dumps(captions, ensure_ascii=False),
        caption_main=captions[0] if captions else "",
        ui_text=parsed.ui_text,
        components_json=json.dumps(parsed.components, ensure_ascii=False),
        n_components=parsed.n_components,
        image_path=stored_path(image_path, root),
        semantic_image_path=stored_path(semantic_path, root) if semantic_path else None,
        width=width,
        height=height,
        category=row.get("category") or "",
        play_store_name=row.get("play_store_name") or "",
    )
    return PreparedScreen(
        record, parser.warning_count,
        int(not image_existed), int(image_existed),
        int(semantic_path is not None and not semantic_existed),
        int(semantic_path is not None and semantic_existed),
    )


def build_dataset(config: dict[str, Any]) -> dict[str, Any]:
    """Đọc toàn bộ split, chuẩn bị batch song song có giới hạn và upsert từng màn hình."""
    evidence_path = config["paths"]["inspection_evidence"]
    if not evidence_path.exists():
        raise DatasetStopError("Run scripts/01_inspect_dataset.py before building")
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    if evidence["status"] != "PASS":
        raise DatasetStopError("STOP: inspection did not pass; no dataset build is permitted")
    if (
        evidence["requested_dataset"] != config["dataset"]["name"]
        or evidence["revision"] != config["dataset"]["revision"]
        or set(evidence["splits"]) != set(config["dataset"]["splits"])
    ):
        raise DatasetStopError("Dataset configuration changed; rerun inspection")
    configure_hf_cache(config)
    from datasets import Image as DatasetImage, load_dataset

    for name in ("raw", "images", "images_semantic"):
        config["paths"][name].mkdir(parents=True, exist_ok=True)
    splits = load_dataset(
        config["dataset"]["name"], revision=config["dataset"]["revision"],
        cache_dir=str(config["paths"]["datasets_cache"]),
    )
    if set(splits) != set(config["dataset"]["splits"]):
        raise ValueError(f"Unexpected splits: {list(splits)}")
    summary: dict[str, Any] = {
        "dataset": config["dataset"]["name"],
        "resolved_dataset": evidence["resolved_dataset"],
        "revision": config["dataset"]["revision"],
        "rows_per_split": {}, "parser_warnings": 0,
        "images_saved": 0, "images_skipped": 0,
        "semantic_saved": 0, "semantic_skipped": 0,
    }
    seen_ids: set[int] = set()
    pending_commits = 0
    with ScreenDatabase(config["paths"]["database"]) as database:
        with ThreadPoolExecutor(max_workers=config["build"]["workers"]) as executor:
            for split in config["dataset"]["splits"]:
                dataset = splits[split]
                required = ["screenId", "captions", "app_package_name", "view_hierarchy", "image"]
                if "view_hierarchy" not in dataset.column_names:
                    raise DatasetStopError(f"STOP: {split}: view_hierarchy is missing")
                if "image_semantic" in dataset.column_names:
                    required.append("image_semantic")
                required.extend(name for name in ("category", "play_store_name") if name in dataset.column_names)
                dataset = dataset.select_columns(required)
                for column in ("image", "image_semantic"):
                    if column in dataset.column_names:
                        dataset = dataset.cast_column(column, DatasetImage(decode=False))
                processed = 0
                worker = partial(prepare_screen, split=split, config=config)
                with tqdm(total=len(dataset), desc=split, unit="screen") as progress:
                    for batch in dataset.iter(batch_size=config["build"]["batch_size"]):
                        rows = [
                            {name: values[index] for name, values in batch.items()}
                            for index in range(len(batch["screenId"]))
                        ]
                        for row in rows:
                            screen_id = int(row["screenId"])
                            if screen_id in seen_ids:
                                raise ValueError(f"Duplicate screenId across dataset: {screen_id}")
                            seen_ids.add(screen_id)
                        for prepared in executor.map(worker, rows):
                            database.upsert(prepared.record)
                            for key in (
                                "parser_warnings", "images_saved", "images_skipped",
                                "semantic_saved", "semantic_skipped",
                            ):
                                summary[key] += getattr(prepared, key)
                            processed += 1
                            pending_commits += 1
                            if pending_commits >= config["database"]["commit_every"]:
                                database.commit()
                                pending_commits = 0
                            progress.update(1)
                summary["rows_per_split"][split] = processed
                if processed != len(dataset):
                    raise ValueError(f"Row count mismatch for {split}")
                database.commit()
        summary["dataset_rows"] = sum(len(splits[split]) for split in splits)
        summary["db_rows"] = database.count()
        if summary["db_rows"] != summary["dataset_rows"]:
            raise ValueError(f"Database row count does not match dataset: {summary}")
    config["paths"]["build_summary"].write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    LOGGER.info("Build finished: %s", summary)
    return summary
