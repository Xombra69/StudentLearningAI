from app.rag import retriever
from app.utils.llm_client import ask_llm

STYLES = {
    True: ("Give a thorough, well-organised explanation of about 250 to 400 words. "
           "Start with a direct definition or answer, then explain the key ideas step "
           "by step. Use short headings or bullet points where they help, and include "
           "examples, formulas, types or comparisons that appear in the material. "
           "End with a one-line summary. If the material covers only part of the "
           "question, explain that part fully and say what is not covered. "
           "Do not pad the answer with anything that is not in the material."),
    False: "Answer in two to four sentences.",
}
PASSAGES = {True: 8, False: 4}


def answer(student_id, question, detailed=True, subject_id=None):
    print("Searching your notes...", flush=True)
    passages = retriever.search(student_id, question, top_k=PASSAGES[detailed],
                                subject_id=subject_id)
    if not passages:
        return {"answer": "There is no study material to search yet. "
                          "Add files on the Library page first.", "sources": []}
    context = "\n\n".join(p["text"] for p in passages)
    prompt = (
        "You are a patient tutor. Answer using ONLY the study material below. "
        f"{STYLES[detailed]} Start directly with the answer. Never use phrases "
        "such as 'Based on the study material'. "
        "If it does not contain the answer, reply exactly: NOT_FOUND\n\n"
        f"Study material:\n{context}\n\nQuestion: {question}"
    )
    try:
        reply = ask_llm(prompt, timeout=60).strip()
    except Exception:
        return {
            "answer": "AI is busy. Closest passage from your notes:\n\n" + passages[0]["text"],
            "sources": [passages[0]["source"]],
        }
    if "NOT_FOUND" in reply:
        return {"answer": "Your study material doesn't cover this.", "sources": []}
    return {"answer": reply, "sources": sorted({p["source"] for p in passages})}
