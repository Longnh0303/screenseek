"""BM25 chỉ dùng UI text và tên ứng dụng, tuyệt đối không dùng caption."""

from collections import Counter
import logging
import pickle
import re
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi
from scipy.sparse import csr_matrix

from screenseek.artifacts import fingerprint

LOGGER = logging.getLogger(__name__)
DEFAULT_STOPWORDS = frozenset("a an and are as at be by for from has have in is it of on or that the this to was were with".split())


def tokenize(text: str, stopwords: set[str] | frozenset[str] = DEFAULT_STOPWORDS) -> list[str]:
    """Tách token chữ/số tiếng Anh, bỏ stopword và token một ký tự."""
    return [token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 1 and token not in stopwords]


class LexicalIndex:
    """Lưu BM25Okapi và ma trận sparse tương đương để đánh giá theo batch."""

    def __init__(self, rows: list[dict[str, Any]], stopwords: list[str] | None = None, k1: float = 1.5, length_normalization: float = 0.75, epsilon: float = 0.25) -> None:
        """Xây corpus từ đúng hai trường được phép, không đọc caption."""
        self.ids = np.asarray([row["screen_id"] for row in rows], dtype=np.int64)
        self.stopwords = frozenset(stopwords) if stopwords is not None else DEFAULT_STOPWORDS
        corpus = [tokenize((row.get("ui_text") or "") + " " + (row.get("play_store_name") or ""), self.stopwords) for row in rows]
        if not any(corpus):
            self.bm25 = None
            self.vocabulary = {}
            self.weights = csr_matrix((0, len(rows)), dtype=np.float32)
            return
        self.bm25 = BM25Okapi(corpus, k1=k1, b=length_normalization, epsilon=epsilon)
        self.vocabulary = {term: position for position, term in enumerate(sorted(self.bm25.idf))}
        term_indices, document_indices, values = [], [], []
        for document, counts in enumerate(self.bm25.doc_freqs):
            length = self.bm25.doc_len[document]
            for term, frequency in counts.items():
                term_indices.append(self.vocabulary[term])
                document_indices.append(document)
                values.append(self.bm25.idf[term] * frequency * (self.bm25.k1 + 1) / (frequency + self.bm25.k1 * (1 - self.bm25.b + self.bm25.b * length / self.bm25.avgdl)))
        self.weights = csr_matrix((np.asarray(values, dtype=np.float64), (term_indices, document_indices)), shape=(len(self.vocabulary), len(rows)))

    def scores(self, queries: list[str]) -> np.ndarray:
        """Tính điểm giống BM25Okapi, giữ nguyên tần suất token truy vấn."""
        query_indices, term_indices, values = [], [], []
        for position, query in enumerate(queries):
            for term, count in Counter(tokenize(query, self.stopwords)).items():
                if term in self.vocabulary:
                    query_indices.append(position)
                    term_indices.append(self.vocabulary[term])
                    values.append(count)
        matrix = csr_matrix((values, (query_indices, term_indices)), shape=(len(queries), len(self.vocabulary)), dtype=np.float64)
        return (matrix @ self.weights).toarray()

    def search(self, query: str, k: int) -> list[tuple[int, float]]:
        """Xếp hạng ổn định theo điểm giảm dần, hòa điểm theo ID tăng dần."""
        scores = self.scores([query])[0]
        order = np.lexsort((self.ids, -scores))[:k]
        return [(int(self.ids[position]), float(scores[position])) for position in order]


def load_lexical(config: dict[str, Any], rows: list[dict[str, Any]], gallery: str) -> LexicalIndex:
    """Cache theo corpus và stopword, chỉ nạp pickle do dự án tự tạo."""
    settings = config["search"]
    parameters = {"k1": settings["bm25_k1"], "length_normalization": settings["bm25_b"], "epsilon": settings["bm25_epsilon"]}
    signature = fingerprint([[(row["screen_id"], row.get("ui_text"), row.get("play_store_name")) for row in rows], settings["stopwords"], parameters])
    path = config["paths"]["indexes"] / f"bm25_{gallery}.pkl"
    if path.exists():
        with path.open("rb") as stream:
            stored = pickle.load(stream)
        if stored["signature"] == signature:
            LOGGER.info("BM25 cache hit: %s", gallery)
            return stored["index"]
    index = LexicalIndex(rows, settings["stopwords"], **parameters)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with temporary.open("wb") as stream:
        pickle.dump({"signature": signature, "index": index}, stream, protocol=pickle.HIGHEST_PROTOCOL)
    temporary.replace(path)
    return index
