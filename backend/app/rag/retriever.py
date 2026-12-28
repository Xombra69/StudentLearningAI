import json
import os
import threading
from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding

from app.config import BASE_DIR
from app.rag.ingest import load_pages

INDEX_DIR = BASE_DIR / "data" / "indexes"      # one search index per student
MODEL_NAME = "BAAI/bge-small-en-v1.5"
BATCH = 16      # passages embedded at once; small batches need much less memory

changing = threading.RLock()        # held while a library and its index change
_index_file = threading.Lock()      # held while an index file is opened or replaced
_model = threading.Lock()


@lru_cache(maxsize=1)
def _load_model():
    return TextEmbedding(MODEL_NAME)


def get_model():
    with _model:        # two threads must not load it twice
        return _load_model()


def _read_index(path):
    with _index_file, np.load(path) as index:
        return index["vectors"], json.loads(str(index["chunks"]))


def index_path(student_id):
    return INDEX_DIR / f"{student_id}.npz"


def chunk_pages(pages, size=100, overlap=20):
    """Split each page into overlapping pieces of about 100 words."""
    chunks = []
    for page in pages:
        words = page["text"].split()
        for start in range(0, len(words), size - overlap):
            text = " ".join(words[start:start + size])
            chunks.append({"source": page["source"], "subject_id": page["subject_id"],
                           "page": page["page"], "text": text})
            if start + size >= len(words):
                break
    return chunks


def build_index(student_id):
    """Bring one student's search index up to date. Returns the number of chunks.

    Passages that were already indexed keep their vectors, so only new text is embedded."""
    with changing:
        return _build_index(student_id)


def _build_index(student_id):
    chunks = chunk_pages(load_pages(student_id))
    path = index_path(student_id)
    if not chunks:
        with _index_file:
            path.unlink(missing_ok=True)
        return 0
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    known = {}
    if path.exists():
        old_vectors, old_chunks = _read_index(path)
        known = {c["text"]: v for c, v in zip(old_chunks, old_vectors)}
    new = list(dict.fromkeys(c["text"] for c in chunks if c["text"] not in known))
    if new:
        known.update(zip(new, get_model().embed(new, batch_size=BATCH)))
    vectors = np.array([known[c["text"]] for c in chunks])
    temporary = path.with_suffix(".tmp.npz")
    np.savez(temporary, vectors=vectors, chunks=np.array(json.dumps(chunks)))
    with _index_file:       # searches see the old index or the new one, never half of it
        os.replace(temporary, path)
    return len(chunks)


def search(student_id, question, top_k=3, subject_id=None):
    """Closest passages in this student's library (optionally one subject only)."""
    path = index_path(student_id)
    if not path.exists() and not build_index(student_id):
        return []
    vectors, chunks = _read_index(path)
    keep = np.array([subject_id is None or c["subject_id"] == subject_id for c in chunks])
    if not keep.any():
        return []
    query = next(iter(get_model().query_embed(question)))
    norms = np.linalg.norm(vectors, axis=1) * np.linalg.norm(query)
    scores = np.where(keep, vectors @ query / np.where(norms == 0, 1, norms), -np.inf)
    best = [i for i in np.argsort(scores)[::-1][:top_k] if keep[i]]
    return [{**chunks[i], "score": float(scores[i])} for i in best]
