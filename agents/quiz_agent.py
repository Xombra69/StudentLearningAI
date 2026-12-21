import json
import random

from database import db
from rag import retriever
from utils.llm_client import ask_llm


def generate_quiz(topic, count=5):
    if not retriever.INDEX_PATH.exists():
        retriever.build_index()
    passages = retriever.search(topic, top_k=6)
    context = "\n\n".join(p["text"] for p in passages)
    prompt = (
        f"Using ONLY the study material below, write {count} multiple-choice "
        f"questions about '{topic}'. If the material does not cover the topic, "
        "return []. Return only a JSON list. Each item has: "
        '"question" (text), "options" (4 different strings), '
        '"answer" (the exact text of the correct option), '
        '"explanation" (one or two sentences).\n\n'
        f"Study material:\n{context}"
    )
    reply = ask_llm(prompt)
    items = json.loads(reply[reply.find("["):reply.rfind("]") + 1])
    questions = []
    for q in items:
        if len(set(q["options"])) == 4 and q["answer"] in q["options"]:
            random.shuffle(q["options"])
            questions.append(q)
    return questions


def evaluate(questions, answers):
    """Return the score and a list of (question, given, correct) mistakes."""
    mistakes = [
        (q["question"], given or "Not answered", q["answer"])
        for q, given in zip(questions, answers)
        if given != q["answer"]
    ]
    return len(questions) - len(mistakes), mistakes


def submit(student_id, topic, questions, answers):
    score, mistakes = evaluate(questions, answers)
    db.add_quiz_result(student_id, topic, score, len(questions), mistakes)
    return score