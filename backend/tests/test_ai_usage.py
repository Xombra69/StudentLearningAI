from app.database import db
from scripts import ai_usage


def test_usage_report(sid, capsys):
    ai_usage.main(db.DB_PATH)
    assert "No AI use" in capsys.readouterr().out
    with db.get_connection() as conn:
        conn.executemany(
            "INSERT INTO agent_runs (student_id, kind, outcome, seconds, calls, input_tokens, "
            "output_tokens, created_at) VALUES (?, ?, 'finished', 2, ?, ?, ?, '2030-01-01')",
            [(sid, "quiz", 1, 5000, 2000), (sid, "quiz", 1, 5000, 2000), (sid, "files", 0, 0, 0)])
    ai_usage.main(db.DB_PATH)
    report = capsys.readouterr().out
    assert "0.0065" in report and "0.0130" in report and "files" not in report
