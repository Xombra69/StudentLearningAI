import json
from types import SimpleNamespace

import pytest

from app.agents import quiz_agent
from app.database import db


def unique(start, n):
    return [f"Unique question number {start + i} zeta{start + i}" for i in range(n)]


@pytest.fixture
def ai(monkeypatch):
    """Fake AI: script holds the questions to return, prompts what it was asked."""
    ai = SimpleNamespace()
    ai.script, ai.prompts = [], []

    def ask(prompt, timeout=30):
        ai.prompts.append(prompt)
        return json.dumps([{"question": t, "options": ["A", "B", "C", "D"], "answer": "A",
                            "explanation": "Because."} for t in ai.script.pop(0)])

    monkeypatch.setattr(
        quiz_agent.retriever, "search",
        lambda student_id, topic, top_k=3, subject_id=None: [
            {"text": f"PASSAGE-{i}", "score": 0.80 - i * 0.002} for i in range(30)])
    monkeypatch.setattr(quiz_agent, "ask_llm", ask)
    return ai


@pytest.mark.parametrize("count, passages", [(5, 8), (10, 13), (15, 18)])
def test_quiz_size(sid, ai, count, passages):
    ai.script.append(unique(100, count + 2))
    assert len(quiz_agent.generate_quiz("topic", count, sid)) == count
    assert ai.prompts[-1].count("PASSAGE-") == passages


def test_repeats_are_removed_and_history_saved(sid, ai):
    db.add_asked_questions(sid, "graphs", ["What is a node?"])
    ai.script.append(["What is a node in a graph?"] + unique(900, 6))
    texts = [q["question"] for q in quiz_agent.generate_quiz("graphs", 5, sid)]
    assert len(texts) == 5
    assert "What is a node in a graph?" not in texts
    assert "- What is a node?" in ai.prompts[-1]
    assert len(db.get_asked_questions(sid, "graphs")) == 6


def test_asks_again_when_too_few(sid, ai):
    ai.script += [unique(2000, 3), unique(3000, 4)]
    assert len(quiz_agent.generate_quiz("retry topic", 5, sid)) == 5
    assert len(ai.prompts) == 2


def test_topic_not_in_the_notes(sid, ai):
    ai.script.append([])
    assert len(quiz_agent.generate_quiz("unknown", 5, sid)) == 0
    assert len(ai.prompts) == 1
