import json
import random
import re

from app.database import db
from app.rag import retriever
from app.utils.llm_client import ask_llm

KEYS = ("question", "options", "answer", "explanation")


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def is_repeat(question, others, limit=0.6):
    """True if the question shares 60% or more of its words with an earlier one."""
    a = words(question)
    return any(len(a & words(o)) / max(1, len(a | words(o))) >= limit for o in others)


def is_valid(q):
    return (isinstance(q, dict) and all(k in q for k in KEYS)
            and isinstance(q["options"], list) and len(set(q["options"])) == 4
            and q["answer"] in q["options"])


def pick_passages(student_id, topic, count, subject_id=None):
    """A different random selection of relevant passages each time."""
    found = retriever.search(student_id, topic, top_k=60, subject_id=subject_id)
    if not found:
        return []
    best = found[0]["score"]
    close = [p for p in found if p["score"] >= best - 0.12]
    random.shuffle(close)
    return close[:max(6, count + 3)]


def ask_for_questions(topic, wanted, passages, avoid):
    context = "\n\n".join(p["text"] for p in passages)
    earlier = ""
    if avoid:
        earlier = ("Do NOT repeat or rephrase these earlier questions:\n"
                   + "\n".join("- " + q for q in avoid[:40]) + "\n\n")
    prompt = (
        f"Using ONLY the study material below, write {wanted} multiple-choice "
        f"questions about '{topic}'. Each question must test a DIFFERENT fact or "
        "concept. If the material does not cover the topic, return []. "
        "Return only a JSON list. Each item has: "
        '"question" (text), "options" (4 different strings), '
        '"answer" (the exact text of the correct option), '
        '"explanation" (one or two sentences).\n\n'
        f"{earlier}Study material:\n{context}"
    )
    reply = ask_llm(prompt, timeout=60 if wanted <= 7 else 90)
    return json.loads(reply[reply.find("["):reply.rfind("]") + 1])


def _write(topic, count, avoid, pick):
    """Up to count new questions. pick() returns the passages for each request."""
    questions = []
    for attempt in range(2):
        passages = pick()
        if not passages:
            break
        seen = avoid + [q["question"] for q in questions]
        items = ask_for_questions(topic, count - len(questions) + 2, passages, seen)
        if not items:
            break
        for q in items:
            if is_valid(q) and not is_repeat(q["question"], seen):
                seen.append(q["question"])
                random.shuffle(q["options"])
                questions.append(q)
        if len(questions) >= count:
            break
    return questions[:count]


def generate_quiz(topic, count, student_id, subject_id=None):
    questions = _write(topic, count, db.get_asked_questions(student_id, topic),
                       lambda: pick_passages(student_id, topic, count, subject_id))
    if questions:
        db.add_asked_questions(student_id, topic.strip(), [q["question"] for q in questions])
    return questions


def closest_passages(topic, pages, limit=80):
    """The passages that share most words with the topic, in their own order. All of a short
    text. No search model: reading a long file with it takes minutes on a small server."""
    passages = [text for _, text in retriever.chunk_pages(pages)]
    if len(passages) <= limit:
        return [{"text": text} for text in passages]
    wanted = {w for w in words(topic) if len(w) > 2}
    ranked = sorted(range(len(passages)), key=lambda n: -len(wanted & words(passages[n])))
    return [{"text": passages[n]} for n in sorted(ranked[:limit])]


def generate_class_quiz(topic, count, pages, avoid):
    """Questions for a class from the text a faculty member gave. avoid: earlier questions."""
    passages = closest_passages(topic, pages)
    return _write(topic, count, avoid, lambda: passages)


def evaluate(questions, answers):
    """Return the score and a list of (question, given, correct) mistakes."""
    mistakes = [
        (q["question"], given or "Not answered", q["answer"])
        for q, given in zip(questions, answers)
        if given != q["answer"]
    ]
    return len(questions) - len(mistakes), mistakes


def submit(student_id, topic, questions, answers, subject_id=None):
    score, mistakes = evaluate(questions, answers)
    db.add_quiz_result(student_id, topic, score, len(questions), mistakes, subject_id)
    return score
