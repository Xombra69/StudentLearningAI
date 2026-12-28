"""Turns text into vectors and finds the closest passages."""
import math
import threading
from functools import lru_cache

from fastembed import TextEmbedding

from app import config
from app.database import db

MODEL_NAME = "BAAI/bge-small-en-v1.5"
BATCH = 16      # passages embedded at once; small batches need much less memory

_model = threading.Lock()


@lru_cache(maxsize=1)
def _load_model():
    # A small server shares a large machine: one thread per processor would waste its memory
    return TextEmbedding(MODEL_NAME, threads=1 if config.APP_ENV == "production" else None)


def get_model():
    with _model:        # two threads must not load it twice
        return _load_model()


def chunk_pages(texts, size=100, overlap=20):
    """Split each page into overlapping pieces of about 100 words: (page, text)."""
    chunks = []
    for page, text in enumerate(texts, start=1):
        words = text.split()
        for start in range(0, len(words), size - overlap):
            chunks.append((page, " ".join(words[start:start + size])))
            if start + size >= len(words):
                break
    return chunks


def embed_pages(texts):
    """The passages of a file with their vectors: (page, text, vector)."""
    chunks = chunk_pages(texts)
    vectors = get_model().embed([text for _, text in chunks], batch_size=BATCH)
    return [(page, text, vector) for (page, text), vector in zip(chunks, vectors, strict=True)]


def search(student_id, question, top_k=3, subject_id=None):
    """Closest passages in this student's library (optionally one subject only)."""
    if not db.list_documents(student_id, subject_id):
        return []       # do not load the model for an empty library
    query = next(iter(get_model().query_embed(question)))
    found = db.search_chunks(student_id, query, top_k, subject_id)
    return [{**p, "score": 0.0 if math.isnan(p["score"]) else p["score"]} for p in found]


if __name__ == "__main__":      # used while building the server, to store the model
    print("The search model is ready:", len(next(iter(get_model().embed(["test"])))))
