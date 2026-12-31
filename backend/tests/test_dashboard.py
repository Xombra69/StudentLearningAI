"""The numbers on the student's dashboard."""
from datetime import date, timedelta

import pytest

from app.database import db
from app.services import progress
from app.utils import clock
from tests.database import add_student, root

DAY = date(2026, 1, 10)


@pytest.mark.parametrize("ago, now, best", [
    ([], 0, 0), ([0], 1, 1), ([1], 1, 1), ([2], 0, 1), ([0, 1, 2], 3, 3), ([1, 2], 2, 2),
    ([0, 2, 3, 4], 1, 3), ([5, 6, 0, 1], 2, 2)])
def test_streaks(ago, now, best):
    days = [DAY - timedelta(days=n) for n in ago]
    assert progress.streaks(days, DAY) == {"streak": now, "best_streak": best}


def test_quizzes_count(sid):
    subject = db.add_subject(sid, "Maths")
    for score in (4, 1):
        db.add_quiz_result(sid, "Trees", score, 5, [], subject)
    other = add_student("Other", "BSc")
    db.add_quiz_result(other, "Trees", 5, 5, [], db.add_subject(other, "Maths"))
    seen = progress.dashboard(sid)
    assert (seen["quizzes"], seen["average"], seen["streak"], seen["best_streak"]) == (2, 50, 1, 1)
    # 19:00 UTC is already the next day in India
    root("UPDATE app.quiz_attempts SET submitted_at = '2026-01-05T19:00Z' WHERE student_id = %s", (sid,))
    assert db.get_active_days(sid) == [date(2026, 1, 6)]
    assert progress.dashboard(sid, clock.today())["streak"] == 0
