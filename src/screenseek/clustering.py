"""Phân cụm CLIP bằng K-means, chọn silhouette và mô tả bằng caption."""

from collections import Counter
import json
import logging
from pathlib import Path
import time
from typing import Any

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.manifold import TSNE
from sklearn.metrics import silhouette_score
from threadpoolctl import threadpool_limits

from screenseek.artifacts import fingerprint, markdown_table, read_screens, write_json
from screenseek.db import ScreenDatabase
from screenseek.evaluation import save_figure

LOGGER = logging.getLogger(__name__)


def suggest_name(words: list[str]) -> str:
    """Gợi ý tên tiếng Việt theo từ khóa nổi bật, không dùng LLM."""
    tokens = set(words)
    specific_rules = [
        ("Cài đặt và danh sách", {"settings", "list"}),
        ("Chào mừng / giới thiệu ứng dụng", {"welcome", "login", "log"}),
        ("Đăng nhập và mạng xã hội", {"login", "social", "account"}),
        ("Tìm kiếm và màn hình trống", {"search", "blank"}),
        ("Tin tức và thể thao", {"news", "sports"}),
        ("Bản đồ và thời tiết", {"map", "weather"}),
        ("Hộp thoại thông tin", {"pop", "information"}),
        ("Mua sắm và ẩm thực", {"shopping", "food"}),
        ("Menu và tùy chọn", {"list", "options"}),
    ]
    for name, keywords in specific_rules:
        if keywords <= tokens:
            return name
    rules = [("Đăng nhập và tài khoản", {"login", "sign", "password", "account", "email"}),
             ("Mua sắm và sản phẩm", {"shopping", "cart", "buy", "price", "product", "products"}),
             ("Bản đồ và địa điểm", {"map", "location", "weather", "city", "places"}),
             ("Hình ảnh và thư viện", {"photo", "image", "camera", "photos", "picture"}),
             ("Âm nhạc và phát nội dung", {"music", "radio", "song", "play", "video"}),
             ("Cài đặt và tùy chọn", {"settings", "options", "toggle", "preferences"}),
             ("Tin tức và bài viết", {"news", "article", "read", "stories"}),
             ("Lịch và thời gian", {"calendar", "date", "time", "alarm", "clock"}),
             ("Menu và danh sách", {"menu", "list", "items", "navigation"}),
             ("Trò chơi và tương tác", {"game", "score", "level", "games"})]
    name, overlap = max(((name, len(tokens & keywords)) for name, keywords in rules), key=lambda item: item[1])
    return name if overlap else "Giao diện tổng hợp"


def cluster_descriptions(config: dict[str, Any], rows: list[dict[str, Any]], vectors: np.ndarray, labels: np.ndarray, centers: np.ndarray) -> list[dict[str, Any]]:
    """Tính từ TF-IDF, component/category phổ biến và ảnh gần tâm nhất."""
    settings = config["clustering"]
    texts = [" ".join(json.loads(row["captions_json"])) for row in rows]
    vectorizer = TfidfVectorizer(stop_words=settings["tfidf_stopwords"])
    features = vectorizer.fit_transform(texts)
    vocabulary = vectorizer.get_feature_names_out()
    result = []
    for cluster_id, center in enumerate(centers):
        positions = np.flatnonzero(labels == cluster_id)
        scores = np.asarray(features[positions].mean(axis=0)).ravel()
        top = np.argsort(-scores, kind="stable")[:settings["top_words"]]
        words = vocabulary[top].tolist()
        components: Counter[str] = Counter()
        categories: Counter[str] = Counter()
        for position in positions:
            components.update(json.loads(rows[position]["components_json"]))
            categories.update([rows[position]["category"] or "Không rõ"])
        distances = ((vectors[positions] - center) ** 2).sum(axis=1)
        representatives = positions[np.argsort(distances, kind="stable")[:settings["representatives"]]]
        top_categories = categories.most_common(settings["top_categories"])
        result.append({"cluster_id": cluster_id, "name": suggest_name(words), "screens": len(positions), "keywords": words,
                       "components": components.most_common(settings["top_components"]), "categories": top_categories,
                       "representatives": [rows[position]["screen_id"] for position in representatives]})
    return result


def draw_montage(config: dict[str, Any], rows: list[dict[str, Any]], clusters: list[dict[str, Any]]) -> None:
    """Mỗi cụm một hàng, sáu ảnh gần tâm; nhãn tiếng Việt bằng DejaVu Sans."""
    settings = config["clustering"]
    width, height = settings["montage_cell"]
    header = 30
    image = Image.new("RGB", (width * settings["representatives"], (height + header) * len(clusters)), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(findfont(FontProperties(family=config["figures"]["font_family"])), 15)
    lookup = {row["screen_id"]: row for row in rows}
    for row_index, cluster in enumerate(clusters):
        top = row_index * (height + header)
        draw.text((5, top + 4), f"Cụm {cluster['cluster_id']} — {cluster['name']} ({cluster['screens']} màn hình)", font=font, fill="black")
        for column, screen_id in enumerate(cluster["representatives"]):
            with Image.open(config["paths"]["project_root"] / lookup[screen_id]["image_path"]) as source:
                thumbnail = ImageOps.contain(source.convert("RGB"), (width - 8, height - 22))
                image.paste(thumbnail, (column * width + (width - thumbnail.width) // 2, top + header))
            draw.text((column * width + 8, top + height + header - 20), f"ID {screen_id}", font=font, fill="black")
    image.save(config["paths"]["figures"] / "cluster_montage.png", dpi=(config["figures"]["dpi"],) * 2)


def run_clustering(config: dict[str, Any]) -> dict[str, Any]:
    """Chạy K-means trên toàn bộ ảnh, silhouette/t-SNE trên mẫu seed 42."""
    started = time.perf_counter()
    settings = config["clustering"]
    directory = config["paths"]["embeddings"]
    vectors = np.load(directory / "b32_pad.npy")
    ids = np.load(directory / "b32_pad_ids.npy")
    lookup = {row["screen_id"]: row for row in read_screens(config)}
    rows = [lookup[int(screen_id)] for screen_id in ids]
    signature = fingerprint([json.loads((directory / "b32_pad.json").read_text())["signature"], settings, config["seed"]])
    output = config["paths"]["evaluation"]
    output.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(config["seed"])
    sample = np.sort(rng.choice(len(rows), min(settings["sample_size"], len(rows)), replace=False))
    candidates = []
    models = {}
    with threadpool_limits(limits=config["index"]["threads"]):
        for count in settings["k_values"]:
            path = directory / f"clusters_k{count}.npz"
            if path.exists() and str(np.load(path)["signature"]) == signature:
                cached = np.load(path)
                labels, centers, silhouette = cached["labels"], cached["centers"], float(cached["silhouette"])
            else:
                LOGGER.info("Fitting KMeans: K=%d", count)
                model = KMeans(n_clusters=count, random_state=config["seed"], n_init=settings["n_init"], max_iter=settings["max_iter"])
                labels = model.fit_predict(vectors)
                centers = model.cluster_centers_
                silhouette = float(silhouette_score(vectors[sample], labels[sample], metric="euclidean"))
                np.savez_compressed(path, labels=labels, centers=centers, silhouette=silhouette, signature=signature)
            candidates.append({"k": count, "silhouette": silhouette})
            models[count] = labels, centers
            LOGGER.info("K=%d silhouette=%.6f", count, silhouette)
        best = max(candidates, key=lambda item: (item["silhouette"], -item["k"]))
        labels, centers = models[best["k"]]
        with ScreenDatabase(config["paths"]["database"]) as database:
            database.connection.executemany("UPDATE screens SET cluster_id=? WHERE screen_id=?", [(int(label), int(screen_id)) for label, screen_id in zip(labels, ids)])
        descriptions = cluster_descriptions(config, rows, vectors, labels, centers)
        tsne_path = directory / "tsne_clusters.npz"
        if tsne_path.exists() and str(np.load(tsne_path)["signature"]) == signature:
            coordinates = np.load(tsne_path)["coordinates"]
        else:
            LOGGER.info("Running t-SNE: %d samples", len(sample))
            reduced = PCA(n_components=settings["tsne_pca_dimensions"], random_state=config["seed"]).fit_transform(vectors[sample])
            coordinates = TSNE(n_components=2, perplexity=settings["tsne_perplexity"], max_iter=settings["tsne_max_iter"], init="pca", learning_rate="auto", random_state=config["seed"], n_jobs=config["index"]["threads"]).fit_transform(reduced)
            np.savez_compressed(tsne_path, coordinates=coordinates, signature=signature, sample_ids=ids[sample])
    plt.rcParams["font.family"] = config["figures"]["font_family"]
    figure, axes = plt.subplots(figsize=(9, 5))
    axes.plot([item["k"] for item in candidates], [item["silhouette"] for item in candidates], marker="o")
    axes.axvline(best["k"], linestyle="--", color="tab:red", label=f"K chọn = {best['k']}")
    axes.set(xlabel="Số cụm K", ylabel="Hệ số silhouette", title=f"Chọn K trên cùng mẫu {len(sample):,} màn hình")
    axes.legend()
    save_figure(config, figure, "silhouette_vs_k.png")
    figure, axes = plt.subplots(figsize=(13, 8))
    colors = plt.get_cmap("tab20")
    for cluster in descriptions:
        mask = labels[sample] == cluster["cluster_id"]
        axes.scatter(coordinates[mask, 0], coordinates[mask, 1], s=8, alpha=0.7, color=colors(cluster["cluster_id"]), label=f"{cluster['cluster_id']}: {cluster['name']}")
    axes.set(xlabel="Chiều t-SNE 1", ylabel="Chiều t-SNE 2", title=f"Không gian CLIP B-32 pad — {len(sample):,} màn hình mẫu")
    axes.legend(bbox_to_anchor=(1.02, 1), loc="upper left", markerscale=2, fontsize=8)
    save_figure(config, figure, "tsne_clusters.png")
    draw_montage(config, rows, descriptions)
    result = {"selected_k": best["k"], "silhouette": best["silhouette"], "candidates": candidates, "sample_size": len(sample), "screens": len(rows), "clusters": descriptions, "seconds": time.perf_counter() - started}
    write_json(output / "clusters.json", result)
    report = [
        "# Phân cụm màn hình Phase 2",
        "",
        f"K-means chạy trên toàn bộ **{len(rows):,}** embedding CLIP B-32 pad chuẩn hóa L2, n_init={settings['n_init']}, seed={config['seed']}. K được chọn: **{best['k']}**, silhouette Euclidean **{best['silhouette']:.6f}**, đo trên cùng mẫu {len(sample):,} màn hình cho mọi K.",
        "",
        markdown_table(["K", "Silhouette"], [[item["k"], f"{item['silhouette']:.6f}"] for item in candidates]),
        "",
        "## Mô tả cụm",
        "",
        "Từ khóa là trung bình TF-IDF các caption trong cụm, bỏ stopword tiếng Anh. Caption chỉ dùng diễn giải cụm, không đưa vào BM25. Component đếm theo số node hiển thị; category đếm theo màn hình. Tên tiếng Việt là gợi ý diễn giải từ từ khóa, không phải nhãn ground truth.",
        "",
        markdown_table(["ID", "Tên gợi ý", "Màn hình", "10 từ khóa", "3 component", "3 category", "6 ID gần tâm"], [[item["cluster_id"], item["name"], item["screens"], ", ".join(item["keywords"]), ", ".join(f"{name}: {count}" for name, count in item["components"]), ", ".join(f"{name}: {count}" for name, count in item["categories"]), ", ".join(map(str, item["representatives"]))] for item in descriptions]),
        "",
        "## Hình minh họa",
        "",
        "- `report/figures/silhouette_vs_k.png`: đường chọn K.",
        "- `report/figures/tsne_clusters.png`: cùng mẫu 5.000, PCA 50 chiều trước t-SNE; vị trí không biểu diễn khoảng cách toàn cục chính xác.",
        "- `report/figures/cluster_montage.png`: mỗi hàng một cụm, sáu ảnh có khoảng cách Euclidean đến tâm nhỏ nhất.",
        "",
        "`screens.cluster_id` đã được cập nhật; chạy build lại không xóa nhãn cụm. Cache K-means và t-SNE được kiểm tra theo embedding/cấu hình/seed.",
        "",
    ]
    config["paths"]["cluster_report"].write_text("\n".join(report), encoding="utf-8")
    return result
