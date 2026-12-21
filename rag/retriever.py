import json
from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding

from config import BASE_DIR
from rag.ingest import load_pages

INDEX_PATH = BASE_DIR / "data" / "index.npz"
MODEL_NAME = "BAAI/bge-small-en-v1.5"


@lru_cache(maxsize=1)
def get_model():
    return TextEmbedding(MODEL_NAME)


def chunk_pages(pages, size=100, overlap=20):
    """Split each page into overlapping pieces of about 100 words."""
    chunks = []
    for page in pages:
        words = page["text"].split()
        for start in range(0, len(words), size - overlap):
            text = " ".join(words[start:start + size])
            chunks.append({"source": page["source"], "page": page["page"], "text": text})
            if start + size >= len(words):
                break
    return chunks


def build_index():
    chunks = chunk_pages(load_pages())
    if not chunks:
        raise ValueError("No readable text in data/knowledge_base")
    model = get_model()
    vectors = np.array(list(model.embed([c["text"] for c in chunks])))
    np.savez(INDEX_PATH, vectors=vectors, chunks=np.array(json.dumps(chunks)))
    return len(chunks)


def search(question, top_k=3):
    with np.load(INDEX_PATH) as index:
        vectors = index["vectors"]
        chunks = json.loads(str(index["chunks"]))
    model = get_model()
    query = next(iter(model.query_embed(question)))
    scores = vectors @ query / (np.linalg.norm(vectors, axis=1) * np.linalg.norm(query))
    best = np.argsort(scores)[::-1][:top_k]
    return [{**chunks[i], "score": float(scores[i])} for i in best]


if __name__ == "__main__":
    print("Chunks indexed:", build_index())
    question = input("Ask a question: ")
    for result in search(question):
        print(f"\n[{result['score']:.2f}] {result['source']}, page {result['page']}")
        print(result["text"][:300])