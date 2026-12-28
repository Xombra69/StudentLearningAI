import pytest

from app.database import db


def test_quiz_results_add_up(sid):
    assert db.get_student(sid)["name"] == "Test"
    db.add_quiz_result(sid, "Python", 3, 5, [("What is len([1, 2])?", "1", "2")])
    db.add_quiz_result(sid, "Python", 4, 5)
    result = db.get_topic_performance(sid)[0]
    assert (result["attempts"], result["correct"], result["total"]) == (2, 7, 10)
    assert [m["correct_answer"] for m in db.get_mistakes(sid)] == ["2"]


def test_transaction_saves_everything_or_nothing(sid):
    with pytest.raises(RuntimeError):
        with db.transaction():
            db.add_subject(sid, "Lost")
            assert [s["name"] for s in db.list_subjects(sid)] == ["Lost"]
            raise RuntimeError
    assert db.list_subjects(sid) == []
    with db.transaction():
        db.add_subject(sid, "Kept")
    db.add_subject(sid, "Later")
    assert [s["name"] for s in db.list_subjects(sid)] == ["Kept", "Later"]
