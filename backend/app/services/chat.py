from app.agents import retrieval_agent
from app.database import db


def ask(student_id, question, detailed=True, subject_id=None):
    """Answer from the student's own material and save both messages."""
    result = retrieval_agent.answer(student_id, question, detailed=detailed,
                                    subject_id=subject_id)
    reply = result["answer"]
    if result["sources"]:
        reply += "\n\n*Material searched: " + ", ".join(result["sources"]) + "*"
    db.add_interaction(student_id, "user", question)
    db.add_interaction(student_id, "assistant", reply)
    return reply
