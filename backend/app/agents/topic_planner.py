import json

from app.rag import retriever
from app.utils.llm_client import ask_llm


def fallback(title, count):
    if count == 1:
        return [title]
    return [f"{title}: part {number}" for number in range(1, count + 1)]


def topics_for(title, count, student_id, subject_id=None):
    """Split a study task into `count` session topics using the student's notes."""
    if count == 1:
        return [title]
    try:
        found = retriever.search(student_id, title, top_k=12, subject_id=subject_id)
        context = "\n\n".join(p["text"] for p in found)
        prompt = (
            f"A student will study '{title}' in {count} study sessions. Using ONLY "
            f"the study material below, list exactly {count} short session topics "
            "(3 to 7 words each) in a sensible learning order that together cover "
            "the main ideas of this task. If the material does not cover the task, "
            "return []. Return only a JSON list of strings.\n\n"
            f"Study material:\n{context}"
        )
        reply = ask_llm(prompt, timeout=45)
        items = json.loads(reply[reply.find("["):reply.rfind("]") + 1])
        topics = [str(t).strip() for t in items if str(t).strip()]
    except Exception:
        return fallback(title, count)
    if not topics:
        return fallback(title, count)
    topics = topics[:count]
    while len(topics) < count:
        topics.append(f"Review: {title}")
    return topics
