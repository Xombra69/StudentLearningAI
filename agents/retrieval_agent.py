from rag import retriever
from utils.llm_client import ask_llm


def answer(question):
    if not retriever.INDEX_PATH.exists():
        retriever.build_index()
    print("Searching your notes...", flush=True)
    passages = retriever.search(question, top_k=4)
    context = "\n\n".join(p["text"] for p in passages)
    prompt = (
        "You are a tutor. Answer using ONLY the study material below. "
        "Start directly with the answer. Never use phrases such as "
        "'Based on the study material'. "
        "If it does not contain the answer, reply exactly: NOT_FOUND\n\n"
        f"Study material:\n{context}\n\nQuestion: {question}"
    )
    try:
        reply = ask_llm(prompt).strip()
    except Exception:
        return {
            "answer": "AI is busy. Closest passage from your notes:\n\n" + passages[0]["text"],
            "sources": [passages[0]["source"]],
        }
    if "NOT_FOUND" in reply:
        return {"answer": "Your study material doesn't cover this.", "sources": []}
    return {"answer": reply, "sources": sorted({p["source"] for p in passages})}


if __name__ == "__main__":
    print("Ready.", flush=True)
    result = answer(input("Ask a question: "))
    print(result["answer"])
    print("Material searched:", result["sources"])