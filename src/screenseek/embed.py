"""Encode CLIP có padding trắng, cache kiểm chứng và chuẩn hóa L2."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import json
import logging
from pathlib import Path
import time
from typing import Any

import numpy as np
from PIL import Image, ImageOps
import torch
from tqdm import tqdm

from screenseek.artifacts import fingerprint, read_screens, write_json
from screenseek.config import configure_hf_cache

LOGGER = logging.getLogger(__name__)


def pad_square(image: Image.Image, color: tuple[int, ...] = (255, 255, 255)) -> Image.Image:
    """Giữ toàn bộ giao diện dọc bằng cách thêm nền trắng thành hình vuông."""
    image = image.convert("RGB")
    return ImageOps.pad(image, (max(image.size), max(image.size)), color=color, centering=(0.5, 0.5))


class ClipEncoder:
    """Nạp một model một lần và dùng chung cho ảnh, caption và tìm kiếm."""

    def __init__(self, config: dict[str, Any], model_tag: str, variant: str = "pad") -> None:
        """Khởi tạo model pretrained đúng cấu hình, dùng autocast fp16 trên CUDA."""
        import open_clip
        configure_hf_cache(config)
        self.config = config
        self.tag = model_tag
        self.variant = variant
        self.device = config["embedding"]["device"]
        if self.device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA is required by the configured embedding device")
        torch.manual_seed(config["seed"])
        torch.set_num_threads(config["embedding"]["torch_threads"])
        model_config = config["embedding"]["models"][model_tag]
        self.model, _, self.transform = open_clip.create_model_and_transforms(
            model_config["name"], pretrained=model_config["pretrained"],
            device=self.device, cache_dir=str(config["paths"]["hub_cache"]),
        )
        self.model.eval()
        self.tokenizer = open_clip.get_tokenizer(model_config["name"])

    def preprocess(self, image: Image.Image) -> torch.Tensor:
        """Padding trước transform resize/crop; ablation crop không padding."""
        if self.variant == "pad":
            image = pad_square(image, tuple(self.config["embedding"]["pad_color"]))
        return self.transform(image.convert("RGB"))

    def _autocast(self) -> Any:
        """Chỉ bật fp16 khi model thực sự chạy trên CUDA."""
        return torch.autocast("cuda", dtype=torch.float16) if self.device == "cuda" else nullcontext()

    @torch.inference_mode()
    def encode_text(self, texts: list[str]) -> np.ndarray:
        """Encode danh sách truy vấn thành vector float32 đã chuẩn hóa."""
        outputs = []
        batch_size = self.config["embedding"]["text_batch_size"]
        for offset in range(0, len(texts), batch_size):
            tokens = self.tokenizer(texts[offset:offset + batch_size]).to(self.device)
            with self._autocast():
                vectors = self.model.encode_text(tokens)
            vectors = torch.nn.functional.normalize(vectors.float(), dim=-1)
            outputs.append(vectors.cpu().numpy())
        return np.concatenate(outputs) if outputs else np.empty((0, self.model.text_projection.shape[-1]), dtype=np.float32)

    @torch.inference_mode()
    def encode_image(self, image: Image.Image) -> np.ndarray:
        """Encode một ảnh PIL cho API tìm kiếm ảnh."""
        return self.encode_batch(torch.stack([self.preprocess(image)]))[0]

    @torch.inference_mode()
    def encode_batch(self, batch: torch.Tensor) -> np.ndarray:
        """Chạy batch fp16 rồi chuẩn hóa float32 để lưu và tính inner product."""
        with self._autocast():
            vectors = self.model.encode_image(batch.to(self.device))
        return torch.nn.functional.normalize(vectors.float(), dim=-1).cpu().numpy()


def embedding_signature(config: dict[str, Any], rows: list[dict[str, Any]], tag: str, variant: str, semantic: bool) -> str:
    """Ràng buộc cache với model, tiền xử lý, đường dẫn và phiên bản ảnh."""
    column = "semantic_image_path" if semantic else "image_path"
    files = []
    for row in rows:
        path = config["paths"]["project_root"] / row[column]
        stat = path.stat()
        files.append([row["screen_id"], row[column], stat.st_size, stat.st_mtime_ns])
    return fingerprint([config["embedding"]["models"][tag], variant, semantic, config["embedding"]["pad_color"], files])


def build_embeddings(config: dict[str, Any]) -> dict[str, Any]:
    """Tạo mọi bộ embedding; cache hợp lệ không tải model hay encode lại."""
    rows = read_screens(config)
    directory = config["paths"]["embeddings"]
    directory.mkdir(parents=True, exist_ok=True)
    summary = {}
    for tag, model_config in config["embedding"]["models"].items():
        encoder = None
        jobs = [(variant, False) for variant in model_config["variants"]]
        if tag == "b32":
            jobs.append(("pad", True))
        for variant, semantic in jobs:
            name = f"{tag}_{variant}" + ("_semantic" if semantic else "")
            path = directory / f"{name}.npy"
            ids_path = directory / f"{name}_ids.npy"
            metadata_path = directory / f"{name}.json"
            signature = embedding_signature(config, rows, tag, variant, semantic)
            if path.exists() and ids_path.exists() and metadata_path.exists():
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                vectors = np.load(path, mmap_mode="r")
                if metadata.get("signature") == signature and vectors.shape == tuple(metadata["shape"]) and np.array_equal(np.load(ids_path), [row["screen_id"] for row in rows]):
                    LOGGER.info("Embedding cache hit: %s", name)
                    summary[name] = {**metadata, "cache_hit": True}
                    continue
            if encoder is None:
                encoder = ClipEncoder(config, tag, variant)
            encoder.variant = variant
            column = "semantic_image_path" if semantic else "image_path"
            def load_tensor(row: dict[str, Any]) -> torch.Tensor:
                """Đọc và tiền xử lý một ảnh trên worker CPU."""
                with Image.open(config["paths"]["project_root"] / row[column]) as image:
                    return encoder.preprocess(image)
            started = time.perf_counter()
            outputs = []
            batch_size = model_config["batch_size"]
            with ThreadPoolExecutor(max_workers=config["embedding"]["workers"]) as pool:
                for offset in tqdm(range(0, len(rows), batch_size), desc=name):
                    batch = torch.stack(list(pool.map(load_tensor, rows[offset:offset + batch_size])))
                    outputs.append(encoder.encode_batch(batch))
            vectors = np.concatenate(outputs).astype(np.float32)
            np.save(path, vectors)
            np.save(ids_path, np.asarray([row["screen_id"] for row in rows], dtype=np.int64))
            metadata = {"signature": signature, "shape": list(vectors.shape), "seconds": time.perf_counter() - started,
                        "bytes": path.stat().st_size, "ids_bytes": ids_path.stat().st_size,
                        "model": model_config, "variant": variant, "semantic": semantic}
            write_json(metadata_path, metadata)
            summary[name] = {**metadata, "cache_hit": False}
        del encoder
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    write_json(directory / "summary.json", summary)
    return summary
