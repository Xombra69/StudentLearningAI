import json
from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding

from app.config import BASE_DIR
from app.rag.ingest import load_pages

INDEX_DIR = BASE_DIR / "data" / "indexes"      # one search index per student
MODEL_NAME = "BAAI/bge-small-en-v1.5"


@lru_cache(maxsize=1)
def get_model():
    return TextEmbedding(MODEL_NAME)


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
    """Rebuild one student's search index. Returns the number of chunks."""
    chunks = chunk_pages(load_pages(student_id))
    path = index_path(student_id)
    if not chunks:
        path.unlink(missing_ok=True)
        return 0
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    vectors = np.array(list(get_model().embed([c["text"] for c in chunks])))
    np.savez(path, vectors=vectors, chunks=np.array(json.dumps(chunks)))
    return len(chunks)


def search(student_id, question, top_k=3, subject_id=None):
    """Closest passages in this student's library (optionally one subject only)."""
    path = index_path(student_id)
    if not path.exists() and not build_index(student_id):
        return []
    with np.load(path) as index:
        vectors = index["vectors"]
        chunks = json.loads(str(index["chunks"]))
    keep = np.array([subject_id is None or c["subject_id"] == subject_id for c in chunks])
    if not keep.any():
        return []
    query = next(iter(get_model().query_embed(question)))
    norms = np.linalg.norm(vectors, axis=1) * np.linalg.norm(query)
    scores = np.where(keep, vectors @ query / np.where(norms == 0, 1, norms), -np.inf)
    best = [i for i in np.argsort(scores)[::-1][:top_k] if keep[i]]
    return [{**chunks[i], "score": float(scores[i])} for i in best]
