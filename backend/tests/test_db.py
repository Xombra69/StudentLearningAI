import pytest
from psycopg import errors

from app.database import db
from tests.database import add_student, root


def test_quiz_results_add_up(sid):
    assert db.get_student(sid)["name"] == "Test"
    db.add_quiz_result(sid, "Python", 3, 5, [("What is len([1, 2])?", "1", "2")])
    db.add_quiz_result(sid, "Python", 4, 5)
    assert [(q["score"], q["total"]) for q in db.get_quiz_history(sid)] == [(4, 5), (3, 5)]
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


def test_a_failed_call_undoes_the_whole_transaction(sid):
    with pytest.raises(errors.CheckViolation):
        with db.transaction():
            db.add_subject(sid, "Lost")
            db.add_task(sid, "Task", "2030-01-01", 0)
    with pytest.raises(RuntimeError, match="ignored"):
        with db.transaction():
            db.add_subject(sid, "Lost")
            try:
                db.add_task(sid, "Task", "2030-01-01", 0)
            except errors.CheckViolation:
                pass
    assert db.list_subjects(sid) == []


def test_a_transaction_switches_to_the_student_of_each_call(sid):
    other = add_student("Other", "BSc")
    with db.transaction():
        db.add_subject(sid, "Mine")
        db.add_subject(other, "Theirs")
        assert [s["name"] for s in db.list_subjects(sid)] == ["Mine"]
    assert [s["name"] for s in db.list_subjects(other)] == ["Theirs"]


def test_the_security_rules_still_apply_if_a_query_forgets_the_student(sid):
    other = add_student("Other", "BSc")
    db.add_subject(other, "Theirs")
    with db.get_connection(sid) as conn:
        assert conn.execute("SELECT * FROM app.study_subjects").fetchall() == []
    with db.get_connection() as conn:
        assert conn.execute("SELECT * FROM app.study_subjects").fetchall() == []


def test_lost_connections_are_replaced(sid):
    db.check()
    root("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
         "WHERE usename = 'app_backend' AND datname = current_database()")
    assert db.get_student(sid)["name"] == "Test"


def test_times_survive_the_trip_through_the_database(sid):
    task = db.add_task(sid, "Late", "2030-01-02", 25, topics='["\\u00e9"]')
    db.replace_planned_for(sid, [task], [
        {"task_id": task, "minutes": 25, "start_time": "2030-01-01T00:10", "topic": None}])
    assert db.get_sessions(sid)[0]["start_time"] == "2030-01-01T00:10"
    saved = db.get_all_tasks(sid)[0]
    assert (saved["deadline"], saved["topics"], saved["start_date"]) == (
        "2030-01-02", '["\\u00e9"]', None)
