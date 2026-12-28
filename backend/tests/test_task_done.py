from app.database import db


def test_finishing_a_task_removes_its_planned_sessions(sid):
    task = db.add_task(sid, "Old task", "2020-01-01", 30)
    db.replace_planned_for(sid, [task], [{"task_id": task, "minutes": 25,
                              "start_time": "2030-01-01T18:00"}])
    assert (len(db.get_tasks(sid)), len(db.get_sessions(sid))) == (1, 1)
    db.complete_task(sid, task)
    assert (len(db.get_tasks(sid)), len(db.get_sessions(sid))) == (0, 0)
    assert db.get_all_tasks(sid)[0]["status"] == "done"
