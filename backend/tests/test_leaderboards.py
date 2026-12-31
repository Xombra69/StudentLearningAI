"""Leaderboards: who is named, and what gives points."""
from tests.database import root
from tests.test_class_quizzes import hand_in, quiz, teach  # noqa: F401
from tests.test_courses import course, join  # noqa: F401  (fixtures)
from tests.test_hand_ins import PHOTO
from tests.test_sign_in import as_, fake, people  # noqa: F401
from tests.test_teaching import HOMEWORK


def board(as_, who="Student"):  # noqa: F811
    response = as_(who, "GET", "/leaderboards")
    assert response.status_code == 200, response.text
    return response.json()


def joins(as_, who, joined=True):  # noqa: F811
    response = as_(who, "PUT", "/leaderboards", json={"joined": joined})
    assert response.status_code == 200, response.text
    return response.json()


def names(page):
    return [(r["place"], r["name"], r["points"]) for r in page["boards"][0]["rows"]]


def test_only_those_who_join_are_named(as_, quiz, teach):  # noqa: F811
    teach("open")
    hand_in(as_, quiz, "a", "b", who="Second")
    page = board(as_)
    assert (page["joined"], page["boards"][0]["rows"], page["boards"][0]["members"]) == (False, [], None)
    assert names(joins(as_, "Student")) == [(1, "Student", 0)]      # Second has not joined
    assert board(as_, "Second")["boards"][0]["rows"] == []          # and sees nobody
    assert "Student" not in str(board(as_, "Second"))
    assert names(joins(as_, "Second")) == [(1, "Second", 12), (2, "Student", 0)]
    page = board(as_)
    assert page["boards"][0]["members"] == 2
    other = page["boards"][0]["rows"][0]
    assert (other["me"], other["quizzes"], other["work"], other["streak"]) == (False, None, None, None)
    joins(as_, "Second", False)
    assert names(board(as_)) == [(1, "Student", 0)]
    root("UPDATE app.student_profiles SET leaderboard = true")
    root("UPDATE app.users SET active = false WHERE name = 'Second'")
    assert names(board(as_)) == [(1, "Student", 0)]


def test_points_do_not_tell_a_score_early(as_, quiz, teach):  # noqa: F811
    teach("open")
    hand_in(as_, quiz, "a", "b")                            # one of two is right
    mine = board(as_)["boards"][0]["mine"]
    assert (mine["quizzes"], mine["work"], mine["streak"], mine["points"]) == (10, 0, 2, 12)
    teach("close")
    assert board(as_)["boards"][0]["mine"]["quizzes"] == 10
    assert teach("publish", published=True).status_code == 200
    assert board(as_)["boards"][0]["mine"]["quizzes"] == 12


def test_assignments_and_streaks(as_, people, course, quiz):  # noqa: F811
    made = as_("Teacher", "POST", f"/teaching/courses/{course}/assignments",
               json={**HOMEWORK, "due_at": "2099-01-10T18:00"}).json()["assignments"][0]["id"]
    paper = as_("Teacher", "POST", f"/teaching/courses/{course}/assignments",
                json={**HOMEWORK, "title": "Paper"}).json()["assignments"]
    paper = next(a["id"] for a in paper if a["title"] == "Paper")
    sent = as_("Student", "POST", f"/assignments/{made}/files", files=[("files", ("a.jpg", PHOTO))])
    assert sent.status_code == 200, sent.text
    as_("Teacher", "PUT", f"/teaching/assignments/{paper}/hand-ins", json={"entries": [
        {"student_id": people["Student"], "handed_in": True, "marks": None, "feedback": ""}]})
    assert board(as_)["boards"][0]["mine"]["work"] == 10    # paper is not published yet
    as_("Teacher", "POST", f"/teaching/assignments/{paper}/publish", json={"published": True})
    mine = board(as_)["boards"][0]["mine"]
    assert (mine["work"], mine["streak"], mine["points"]) == (20, 2, 22)

    def active(*ago):
        root("DELETE FROM app.submission_files")
        for n in ago:
            root("INSERT INTO app.submission_files (institution_id, assignment_id, course_id, student_id, "
                 "position, name, kind, size, storage_path, created_at) SELECT institution_id, assignment_id, "
                 "course_id, student_id, %s, 'a', 'jpg', 1, 'x' || %s, now() - make_interval(days => %s) "
                 "FROM app.assignment_submissions WHERE assignment_id = %s", (n + 1, n, n, made))
        return board(as_)["boards"][0]["mine"]["streak"]
    assert [active(0, 1, 2), active(1, 2), active(2, 3), active(0, 2, 3), active(*range(14))] == [
        6, 4, 0, 2, 20]


def test_ties_and_the_first_ten(as_, people, course, quiz):  # noqa: F811
    root("UPDATE app.student_profiles SET leaderboard = true")
    assert names(board(as_)) == [(1, "Second", 0), (1, "Student", 0)]
    home = root("SELECT institution_id AS i FROM app.courses WHERE id = %s", (course,))[0]["i"]
    for n in range(12):
        new = root("INSERT INTO app.users (institution_id, email, name, role) VALUES (%s, %s, %s, 'student') "
                   "RETURNING id", (home, f"x{n}@test.invalid", f"X{n:02}"))[0]["id"]
        root("INSERT INTO app.student_profiles (user_id, institution_id, leaderboard) VALUES (%s, %s, true)",
             (new, home))
        root("INSERT INTO app.enrolments (course_id, student_id, institution_id) VALUES (%s, %s, %s)",
             (course, new, home))
        root("INSERT INTO app.quiz_attempts (institution_id, quiz_id, student_id, score, total) "
             "SELECT institution_id, id, %s, 1, 2 FROM app.quizzes", (new,))
    rows = board(as_)["boards"][0]["rows"]
    assert [r["place"] for r in rows] == [1] * 12 + [13]    # those who share a place stay together
    assert rows[-1]["me"] and board(as_)["boards"][0]["members"] == 14


def test_who_may_ask(as_, people, quiz):  # noqa: F811
    root("UPDATE app.student_profiles SET leaderboard = true")
    assert board(as_, "Outsider")["boards"] == []
    for who in ("Teacher", "Admin"):
        assert as_(who, "GET", "/leaderboards").status_code == 403
        assert as_(who, "PUT", "/leaderboards", json={"joined": True}).status_code == 403
    assert as_("Student", "PUT", "/leaderboards", json={"joined": None}).status_code == 422
