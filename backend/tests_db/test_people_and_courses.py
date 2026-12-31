"""People, marks, class quizzes, jobs and search."""
import pytest
from psycopg import errors

from checks import OFFICIAL, PRIVATE, counts, refused


# ---- People ----

@pytest.mark.parametrize("who, expected", [
    ("admin", {"admin", "teacher", "teacher2", "s1", "s2"}), ("teacher", {"teacher", "s1"}),
    ("s1", {"s1"}), ("b_admin", {"b_admin", "b_teacher", "b_student"}), (None, set())])
def test_who_sees_which_people(acting, w, who, expected):
    with acting(who and getattr(w, who)) as q:
        assert {r["name"] for r in q("SELECT name FROM app.users")} == expected


def test_a_deactivated_user_is_nobody(acting, root, w):
    root("UPDATE app.users SET active = false WHERE id = %s", (w.s1,))
    with acting(w.s1) as q:
        assert set(counts(q, PRIVATE + OFFICIAL + ["users"]).values()) == {0}
        assert q("SELECT * FROM app.sign_in(%s)", (f"test-s1-{w.run}",)).fetchall() == []


@pytest.mark.parametrize("who", ["s1", "teacher"])
def test_nobody_can_give_themselves_a_role(acting, w, who):
    with acting(getattr(w, who)) as q:
        assert q("UPDATE app.users SET role = 'admin'").rowcount == 0


def test_an_administrator_stays_inside_their_institution(acting, w):
    with acting(w.admin) as q:
        assert q("UPDATE app.users SET name = 'x' WHERE institution_id = %s", (w.b,)).rowcount == 0
    refused(acting, w.admin, errors.InsufficientPrivilege,
            "INSERT INTO app.users (institution_id, email, name, role) "
            "VALUES (%s, %s, 'x', 'admin')", (w.b, f"x-{w.run}@test.invalid"))
    refused(acting, w.admin, errors.CheckViolation,
            "UPDATE app.users SET institution_id = %s WHERE id = %s", (w.b, w.s1))
    refused(acting, w.admin, errors.ForeignKeyViolation,
            "INSERT INTO app.enrolments (institution_id, course_id, student_id) "
            "VALUES (%s, %s, %s)", (w.a, w.c1, w.b_student))


def test_the_last_administrator_and_used_roles_are_protected(acting, w):
    refused(acting, w.admin, errors.CheckViolation,
            "UPDATE app.users SET active = false WHERE id = %s", (w.admin,))
    refused(acting, w.admin, errors.CheckViolation,
            "UPDATE app.users SET role = 'admin' WHERE id = %s", (w.s1,))
    refused(acting, w.admin, errors.InsufficientPrivilege,
            "DELETE FROM app.users WHERE id = %s", (w.s2,))


def test_students_change_only_their_look_and_limit(acting, w):
    with acting(w.s1) as q:
        assert q("UPDATE app.student_profiles SET avatar = 'owl', daily_limit = 60").rowcount == 1
    refused(acting, w.s1, errors.InsufficientPrivilege,
            "UPDATE app.student_profiles SET roll_number = '1'")


# ---- Marks and courses ----

def test_students_see_only_published_marks_of_their_own(acting, w):
    with acting(w.s1) as q:
        assert [r["id"] for r in q("SELECT id FROM app.exam_marks")] == [w.mark]
        assert counts(q, ["assignment_submissions", "announcements", "exams"]) == {
            "assignment_submissions": 0, "announcements": 1, "exams": 2}


@pytest.mark.parametrize("who", ["s2", "teacher2", "b_admin", "b_teacher", "b_student"])
def test_people_outside_the_course_see_none_of_it(acting, w, who):
    with acting(getattr(w, who)) as q:
        assert set(counts(q, OFFICIAL).values()) == {0}


@pytest.mark.parametrize("who, rows", [("teacher", 1), ("teacher2", 0), ("admin", 0), ("s1", 0),
                                       ("b_teacher", 0)])
def test_only_the_courses_faculty_change_marks(acting, w, who, rows):
    with acting(getattr(w, who)) as q:
        assert q("UPDATE app.exam_marks SET marks = 41 WHERE id = %s", (w.mark,)).rowcount == rows


@pytest.mark.parametrize("who, rows", [("admin", 1), ("teacher", 0), ("teacher2", 0), ("s1", 0),
                                       ("b_admin", 0), (None, 0)])
def test_only_administrators_set_up_exams(acting, w, who, rows):
    person = who and getattr(w, who)
    with acting(person) as q:
        assert q("UPDATE app.exams SET max_marks = 60 WHERE id = %s", (w.exam,)).rowcount == rows
        assert q("DELETE FROM app.exams WHERE name = 'nothing'").rowcount == 0
    if who != "admin":
        refused(acting, person, errors.InsufficientPrivilege,
                "INSERT INTO app.exams (institution_id, course_id, name, type, max_marks) "
                "VALUES (%s, %s, 'New', 'written', 10)", (w.a, w.c1))


def test_marks_are_checked(acting, w):
    refused(acting, w.teacher, errors.CheckViolation,
            "UPDATE app.exam_marks SET marks = 51 WHERE id = %s", (w.mark,))
    refused(acting, w.admin, errors.CheckViolation,
            "UPDATE app.exams SET max_marks = 39 WHERE id = %s", (w.exam,))
    refused(acting, w.teacher, errors.CheckViolation,
            "UPDATE app.exam_marks SET absent = true WHERE id = %s", (w.mark,))
    refused(acting, w.teacher, errors.ForeignKeyViolation,
            "INSERT INTO app.exam_marks (institution_id, exam_id, course_id, student_id, marks, "
            "entered_by) VALUES (%s, %s, %s, %s, 1, %s)", (w.a, w.exam, w.c1, w.s2, w.teacher))


@pytest.mark.parametrize("sql", [
    "INSERT INTO app.exam_marks (institution_id, exam_id, course_id, student_id, marks, entered_by) "
    "VALUES (%(a)s, %(exam)s, %(c1)s, %(s3)s, 1, %(teacher2)s)",
    "INSERT INTO app.announcements (institution_id, course_id, author_id, title, body) "
    "VALUES (%(a)s, %(c1)s, %(teacher2)s, 'x', 'x')",
    "INSERT INTO app.assignments (institution_id, course_id, created_by, title, due_at) "
    "VALUES (%(a)s, %(c1)s, %(teacher2)s, 'x', now())",
    "INSERT INTO app.quizzes (institution_id, kind, owner_id, course_id, topic, asked, status) "
    "VALUES (%(a)s, 'class', %(teacher2)s, %(c1)s, 'x', 1, 'draft')"])
def test_faculty_cannot_sign_as_someone_else(acting, root, w, sql):
    s3 = w.add("users", institution_id=w.a, role="student", name="s3", email=f"s3-{w.run}@test.invalid")
    w.add("student_profiles", user_id=s3, institution_id=w.a)
    w.add("enrolments", institution_id=w.a, course_id=w.c1, student_id=s3)
    refused(acting, w.teacher, errors.InsufficientPrivilege, sql, {**vars(w), "s3": s3, "add": None})


@pytest.mark.parametrize("who, sees, changes", [
    ("teacher", 1, 1), ("s1", 1, 0), ("admin", 1, 0), ("s2", 0, 0), ("teacher2", 0, 0),
    ("b_admin", 0, 0), ("b_teacher", 0, 0), (None, 0, 0)])
def test_who_sees_and_changes_attendance(acting, w, who, sees, changes):
    with acting(who and getattr(w, who)) as q:
        assert counts(q, ["attendance"]) == {"attendance": sees}
        assert q("UPDATE app.attendance SET present = false").rowcount == changes
        assert q("DELETE FROM app.attendance").rowcount == changes


def test_attendance_stays_with_its_student_and_day(acting, w):
    refused(acting, w.teacher, errors.CheckViolation, "UPDATE app.attendance SET day = '2026-01-06'")
    new = ("INSERT INTO app.attendance (institution_id, course_id, student_id, day, present, "
           "entered_by) VALUES (%s, %s, %s, '2026-01-06', true, %s)")
    refused(acting, w.teacher, errors.ForeignKeyViolation, new, (w.a, w.c1, w.s2, w.teacher))
    refused(acting, w.teacher, errors.InsufficientPrivilege, new, (w.a, w.c1, w.s1, w.teacher2))
    refused(acting, w.s1, errors.InsufficientPrivilege, new, (w.a, w.c1, w.s1, w.s1))


COLLEGE_NEWS = ("INSERT INTO app.announcements (institution_id, course_id, author_id, title, body) "
                "VALUES (%s, NULL, %s, 'x', 'x')")


def test_only_administrators_write_to_the_whole_college(acting, root, w):
    for who in ("teacher", "s1", "b_admin", "b_teacher"):
        refused(acting, getattr(w, who), errors.InsufficientPrivilege, COLLEGE_NEWS,
                (w.a, getattr(w, who)))
    root(COLLEGE_NEWS, (w.a, w.admin))
    for who, rows in (("s2", 1), ("teacher2", 1), ("admin", 2), ("b_admin", 0), ("b_student", 0)):
        with acting(getattr(w, who)) as q:
            assert q("SELECT 1 FROM app.announcements").rowcount == rows, who
    with acting(w.s2) as q:
        assert q("DELETE FROM app.announcements").rowcount == 0
        assert q("SELECT author_name FROM app.announcements").fetchone()["author_name"] == "admin"
    refused(acting, w.admin, errors.InsufficientPrivilege, "UPDATE app.announcements SET body = 'y'")


def test_a_colleagues_edit_keeps_the_first_name(acting, root, w):
    w.add("course_faculty", institution_id=w.a, course_id=w.c1, faculty_id=w.teacher2)
    with acting(w.teacher2) as q:
        assert q("UPDATE app.exam_marks SET marks = 42 WHERE id = %s", (w.mark,)).rowcount == 1
    refused(acting, w.teacher2, errors.InsufficientPrivilege,
            "UPDATE app.exam_marks SET entered_by = %s WHERE id = %s", (w.s1, w.mark))


def test_mark_changes_are_recorded_and_cannot_be_altered(acting, w):
    with acting(w.teacher) as q:
        q("UPDATE app.exam_marks SET marks = 45 WHERE id = %s", (w.mark,))
        assert counts(q, ["audit_logs"]) == {"audit_logs": 0}       # faculty cannot read it
    with acting(w.admin) as q:
        row = q("SELECT * FROM app.audit_logs WHERE record = 'exam_marks' AND record_id = %s "
                "ORDER BY id DESC LIMIT 1", (w.mark,)).fetchone()
        assert (row["actor_id"], row["action"]) == (w.teacher, "update")
        assert (row["old_values"]["marks"], row["new_values"]["marks"]) == (40, 45)
    for sql in ("DELETE FROM app.audit_logs", "UPDATE app.audit_logs SET actor_id = NULL"):
        refused(acting, w.admin, errors.InsufficientPrivilege, sql)
    with acting(w.b_admin) as q:
        assert counts(q, ["audit_logs"])["audit_logs"] > 0
        assert all(r["institution_id"] == w.b for r in q("SELECT institution_id FROM app.audit_logs"))


# ---- Quizzes ----

@pytest.mark.parametrize("who, quizzes, keys", [
    ("s1", {"practice", "open"}, 1), ("s2", set(), 0), ("teacher", {"open", "draft"}, 2),
    ("teacher2", set(), 0), ("admin", {"open", "draft"}, 2), ("b_admin", set(), 0)])
def test_who_sees_quizzes_and_answers(acting, w, who, quizzes, keys):
    with acting(getattr(w, who)) as q:
        seen = {r["id"] for r in q("SELECT id FROM app.quizzes")}
        assert seen == {getattr(w, name) for name in quizzes}
        assert counts(q, ["quiz_questions", "quiz_answer_keys"]) == {
            "quiz_questions": len(quizzes), "quiz_answer_keys": keys}


def test_class_answers_appear_after_handing_in_and_release(acting, root, w):
    def keys():
        with acting(w.s1) as q:
            return counts(q, ["quiz_answer_keys"])["quiz_answer_keys"]

    root("UPDATE app.quizzes SET status = 'closed', results_released = true WHERE id = %s", (w.open,))
    assert keys() == 1                                  # only their practice quiz
    w.add("quiz_attempts", institution_id=w.a, quiz_id=w.open, student_id=w.s1, score=1, total=1)
    assert keys() == 2
    root("UPDATE app.quizzes SET results_released = false WHERE id = %s", (w.open,))
    assert keys() == 1


def test_a_closed_time_window_hides_questions(acting, root, w):
    root("UPDATE app.quizzes SET opens_at = now() + interval '1 day' WHERE id = %s", (w.open,))
    with acting(w.s1) as q:
        assert counts(q, ["quiz_questions"]) == {"quiz_questions": 1}


def test_students_cannot_write_a_class_result_or_a_second_attempt(acting, w):
    sql = ("INSERT INTO app.quiz_attempts (institution_id, quiz_id, student_id, score, total) "
           "VALUES (%s, %s, %s, 1, 1)")
    refused(acting, w.s1, errors.InsufficientPrivilege, sql, (w.a, w.open, w.s1))
    refused(acting, w.s1, errors.UniqueViolation, sql, (w.a, w.practice, w.s1))


SUBMIT = "SELECT app.submit_class_quiz(%s, %s::jsonb)"


def test_the_database_scores_a_class_quiz_once(acting, w):
    for answers in ('[]', '["a", "b"]', '["c"]', '[1]', '[["a"]]'):
        refused(acting, w.s1, errors.CheckViolation, SUBMIT, (w.open, answers))
    with acting(w.s1) as q:
        q(SUBMIT, (w.open, '["a"]'))
        assert q("SELECT app.handed_in_at(%s) AS t", (w.open,)).fetchone()["t"]
        # The score stays hidden until the release
        assert q("SELECT * FROM app.quiz_attempts WHERE quiz_id = %s", (w.open,)).fetchall() == []
    refused(acting, w.s1, errors.UniqueViolation, SUBMIT, (w.open, '["a"]'))
    with acting(w.teacher) as q:
        row = q("SELECT * FROM app.quiz_attempts WHERE quiz_id = %s", (w.open,)).fetchone()
        assert (row["student_id"], row["score"], row["total"]) == (w.s1, 1, 1)
        assert q("SELECT is_correct FROM app.attempt_answers WHERE attempt_id = %s",
                 (row["id"],)).fetchone()["is_correct"] is True
        assert q("UPDATE app.quiz_attempts SET score = 0").rowcount == 0


@pytest.mark.parametrize("who", ["s2", "teacher", "admin", "b_student", None])
def test_only_students_of_the_course_hand_in(acting, w, who):
    refused(acting, who and getattr(w, who), errors.InsufficientPrivilege, SUBMIT, (w.open, '["a"]'))


@pytest.mark.parametrize("change, allowed", [
    ("status = 'draft'", False), ("status = 'closed'", False),
    ("opens_at = now() + interval '1 hour'", False),
    ("closes_at = now() - interval '1 minute'", True),      # a slow server
    ("closes_at = now() - interval '3 minutes'", False)])
def test_handing_in_only_while_open(acting, root, w, change, allowed):
    root(f"UPDATE app.quizzes SET {change} WHERE id = %s", (w.open,))
    if allowed:
        with acting(w.s1) as q:
            q(SUBMIT, (w.open, '[null]'))
    else:
        refused(acting, w.s1, errors.InsufficientPrivilege, SUBMIT, (w.open, '["a"]'))
    refused(acting, w.s1, errors.InsufficientPrivilege, SUBMIT, (w.practice, '["a"]'))


def test_questions_change_only_in_a_draft(acting, root, w):
    for sql in ("UPDATE app.quiz_questions SET question = 'x' WHERE quiz_id = %s",
                "UPDATE app.quiz_answer_keys SET answer = 'b' WHERE question_id = "
                "(SELECT id FROM app.quiz_questions WHERE quiz_id = %s)",
                "DELETE FROM app.quiz_questions WHERE quiz_id = %s"):
        with acting(w.teacher) as q:
            assert q(sql, (w.draft,)).rowcount == 1
        refused(acting, w.teacher, errors.CheckViolation, sql, (w.open,))
    with acting(w.s1) as q:                     # practice quizzes are not affected
        assert q("UPDATE app.quiz_questions SET question = 'x' WHERE quiz_id = %s",
                 (w.practice,)).rowcount == 1
    with acting(w.teacher) as q:                # an open quiz nobody took can go as a whole
        assert q("DELETE FROM app.quizzes WHERE id = %s", (w.open,)).rowcount == 1


def test_results_keep_a_quiz_and_its_student_in_place(acting, root, w):
    refused(acting, w.teacher, errors.CheckViolation,
            "UPDATE app.quizzes SET results_released = true WHERE id = %s", (w.open,))
    with acting(w.s1) as q:
        q(SUBMIT, (w.open, '["a"]'))
    refused(acting, w.teacher, errors.CheckViolation,
            "UPDATE app.quizzes SET status = 'draft' WHERE id = %s", (w.open,))
    refused(acting, w.teacher, errors.ForeignKeyViolation,
            "DELETE FROM app.quizzes WHERE id = %s", (w.open,))
    refused(acting, w.admin, errors.ForeignKeyViolation,
            "DELETE FROM app.enrolments WHERE student_id = %s", (w.s1,))


# ---- Background jobs and search ----

def test_the_worker_takes_each_job_once(acting, w):
    with acting(None) as q:
        assert q("SELECT user_id FROM app.take_next_job()").fetchone()["user_id"] == w.s1
        assert q("SELECT * FROM app.take_next_job()").fetchall() == []


def test_a_restart_recovers_jobs_of_every_user(acting, root, w):
    root("UPDATE app.jobs SET status = 'running', tries = 1 WHERE id = %s", (w.job,))
    with acting(None) as q:
        assert w.job in [r["id"] for r in q("SELECT app.recover_jobs(2, 7) AS id")]
    root("UPDATE app.jobs SET status = 'running', tries = 2 WHERE id = %s", (w.job,))
    with acting(None) as q:
        assert w.job not in [r["id"] for r in q("SELECT app.recover_jobs(2, 7) AS id")]
    assert root("SELECT status FROM app.jobs WHERE id = %s", (w.job,)).fetchone()["status"] == "failed"


def test_one_active_job_per_user(acting, w):
    refused(acting, w.s1, errors.UniqueViolation,
            "INSERT INTO app.jobs (institution_id, user_id, kind, params, uses_ai) "
            "VALUES (%s, %s, 'chat', '{}', true)", (w.a, w.s1))


def test_vector_search_returns_only_own_passages(acting, w):
    sql = "SELECT content FROM app.document_chunks ORDER BY embedding <=> %s::extensions.vector LIMIT 5"
    vector = "[" + ",".join(["0.2"] * 384) + "]"
    with acting(w.s1) as q:
        assert [r["content"] for r in q(sql, (vector,))] == ["x"]
    with acting(w.s2) as q:
        assert q(sql, (vector,)).fetchall() == []


def test_files_and_other_jobs_are_taken_separately(acting, root, w):
    for kind, other in (("files", False), ("chat", True)):
        root("UPDATE app.jobs SET status = 'waiting', kind = %s WHERE id = %s", (kind, w.job))
        with acting(None) as q:
            assert q("SELECT id FROM app.take_job(%s)", (other,)).fetchall() == []
            assert q("SELECT id FROM app.take_job(%s)", (not other,)).fetchone()["id"] == w.job
    root("UPDATE app.jobs SET status = 'waiting' WHERE id = %s", (w.job,))
    with acting(None) as q:
        assert q("SELECT id FROM app.take_job(NULL)").fetchone()["id"] == w.job


def test_assignment_marks_are_recorded_and_keep_their_maximum(acting, w):
    with acting(w.teacher) as q:
        q("UPDATE app.assignment_submissions SET marks = 7 WHERE assignment_id = %s", (w.assignment,))
    with acting(w.admin) as q:
        row = q("SELECT * FROM app.audit_logs WHERE record = 'assignment_submissions' "
                "ORDER BY id DESC LIMIT 1").fetchone()
        assert (row["actor_id"], row["old_values"]["marks"], row["new_values"]["marks"]) == (
            w.teacher, 5, 7)
    for highest in (6, None):
        refused(acting, w.teacher, errors.CheckViolation,
                "UPDATE app.assignments SET max_marks = %s WHERE id = %s", (highest, w.assignment))


# ---- Totals for administrators ----

@pytest.mark.parametrize("who, courses", [("admin", 1), ("b_admin", 0), ("teacher", 0), ("s1", 0),
                                          (None, 0)])
def test_totals_are_for_the_institutions_administrators(acting, root, w, who, courses):
    w.add("quiz_attempts", institution_id=w.a, quiz_id=w.open, student_id=w.s1, score=1, total=1)
    for n in range(5):
        student = w.add("users", institution_id=w.a, role="student", name="x",
                        email=f"x{n}-{w.run}@test.invalid")
        w.add("student_profiles", user_id=student, institution_id=w.a)
        task = w.add("tasks", institution_id=w.a, student_id=student, title="T",
                     deadline="2030-01-01", minutes=30)
        root("INSERT INTO app.study_sessions (institution_id, student_id, task_id, starts_at, "
             "minutes, status, completed_at) VALUES (%s, %s, %s, now(), 30, 'done', now())",
             (w.a, student, task))
    with acting(who and getattr(w, who)) as q:
        assert len(q("SELECT * FROM app.class_quiz_totals()").fetchall()) == courses
        study = q("SELECT * FROM app.study_totals()").fetchone()
        # The practice quiz of student 1 also counts
        assert tuple(study.values()) == ((6, 150, 1) if who == "admin" else (None, None, None))


def test_fewer_than_five_students_give_no_study_total(acting, w):
    with acting(w.admin) as q:      # student 1 did a practice quiz
        assert set(q("SELECT * FROM app.study_totals()").fetchone().values()) == {None}
