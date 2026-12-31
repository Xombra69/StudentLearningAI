"""The set-up of the rules, and private study."""
import pytest
from psycopg import errors

from app.database import postgres
from checks import OFFICIAL, OTHERS, PRIVATE, counts, refused


# ---- The set-up itself ----

def test_every_table_has_row_security_and_a_rule(root):
    rows = root("""SELECT c.relname, c.relrowsecurity,
                          (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid) AS rules
                   FROM pg_class c WHERE c.relnamespace = 'app'::regnamespace
                   AND c.relkind = 'r' AND c.relname <> 'alembic_version'""").fetchall()
    assert len(rows) == 32
    assert [r["relname"] for r in rows if not r["relrowsecurity"] or not r["rules"]] == []


def test_the_api_login_is_restricted(root):
    role = root("""SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolinherit
                   FROM pg_roles WHERE rolname = 'app_backend'""").fetchone()
    assert not any(role.values())
    owned = root("SELECT count(*) AS n FROM pg_class WHERE relowner = 'app_backend'::regrole")
    assert owned.fetchone()["n"] == 0


def test_supabase_public_roles_cannot_reach_the_tables(root):
    rows = root("""SELECT r.rolname, has_schema_privilege(r.oid, 'app', 'USAGE') AS schema,
                          bool_or(has_table_privilege(r.oid, c.oid, 'SELECT')) AS tables
                   FROM pg_roles r, pg_class c
                   WHERE r.rolname IN ('anon', 'authenticated', 'service_role')
                   AND c.relnamespace = 'app'::regnamespace AND c.relkind = 'r'
                   GROUP BY r.oid, r.rolname""").fetchall()
    assert rows and not any(r["schema"] or r["tables"] for r in rows)


def test_functions_with_extra_rights_are_not_public(root):
    rows = root("""SELECT p.proname, p.prosecdef, p.proconfig,
                          has_function_privilege('public', p.oid, 'EXECUTE') AS public
                   FROM pg_proc p WHERE p.pronamespace = 'app'::regnamespace""").fetchall()
    assert rows and not any(r["public"] for r in rows)
    assert all(r["proconfig"] for r in rows if r["prosecdef"])      # fixed search_path


def test_the_real_api_login_works_and_sees_nothing_without_a_user():
    with postgres.connect() as conn:
        assert conn.execute("SELECT current_user AS u").fetchone()["u"] == "app_backend"
        assert set(counts(conn.execute, PRIVATE + OFFICIAL + ["users", "courses"]).values()) == {0}
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute("SELECT * FROM app.alembic_version")


def test_the_user_setting_ends_with_its_transaction():
    with postgres.connect(autocommit=True) as conn:
        with postgres.acting_as(conn, 12345):
            assert conn.execute("SELECT current_setting('app.user_id') AS u").fetchone()["u"] == "12345"
        left = conn.execute("SELECT current_setting('app.user_id', true) AS u").fetchone()["u"]
        assert not left


# ---- Private study ----

def test_a_student_sees_their_own_private_records(acting, w):
    with acting(w.s1) as q:
        assert set(counts(q, PRIVATE).values()) == {1}


@pytest.mark.parametrize("who", OTHERS)
def test_nobody_else_sees_private_records(acting, w, who):
    with acting(getattr(w, who)) as q:
        assert set(counts(q, PRIVATE).values()) == {0}


@pytest.mark.parametrize("who", ["s2", "teacher", "admin", "b_student"])
def test_nobody_else_can_change_private_records(acting, root, w, who):
    before = counts(root, PRIVATE)
    with acting(getattr(w, who)) as q:
        for table in PRIVATE:
            assert q(f"DELETE FROM app.{table}").rowcount == 0, table
        assert q("UPDATE app.notes SET content = 'x'").rowcount == 0
    assert counts(root, PRIVATE) == before


@pytest.mark.parametrize("who", ["s2", "teacher", "admin", "b_student"])
def test_nobody_can_write_records_in_another_students_name(acting, w, who):
    refused(acting, getattr(w, who), errors.InsufficientPrivilege,
            "INSERT INTO app.notes (institution_id, student_id, title, content) "
            "VALUES (%s, %s, 'x', 'x')", (w.a, w.s1))


def test_own_records_cannot_point_to_another_students(acting, w):
    refused(acting, w.s2, errors.ForeignKeyViolation,
            "INSERT INTO app.tasks (institution_id, student_id, subject_id, title, deadline, minutes) "
            "VALUES (%s, %s, %s, 'x', '2030-01-01', 5)", (w.a, w.s2, w.subject))


def test_a_subject_links_only_to_a_course_the_student_takes(acting, w):
    refused(acting, w.s1, errors.ForeignKeyViolation,
            "UPDATE app.study_subjects SET course_id = %s", (w.c2,))


def test_deleting_a_subject_keeps_tasks_and_quizzes(acting, w):
    with acting(w.s1) as q:
        assert q("DELETE FROM app.study_subjects WHERE id = %s", (w.subject,)).rowcount == 1
        assert counts(q, ["documents", "document_chunks", "tasks"]) == {
            "documents": 0, "document_chunks": 0, "tasks": 1}
        row = q("SELECT subject_id, owner_id FROM app.quizzes WHERE id = %s", (w.practice,)).fetchone()
        assert (row["subject_id"], row["owner_id"]) == (None, w.s1)


def test_notifications_can_only_be_marked_as_read(acting, w):
    with acting(w.s1) as q:
        assert q("UPDATE app.notifications SET read_at = now()").rowcount == 1
    with acting(w.s2) as q:
        assert q("UPDATE app.notifications SET read_at = now()").rowcount == 0
    refused(acting, w.s1, errors.InsufficientPrivilege, "UPDATE app.notifications SET title = 'x'")
    for who in ("s1", "teacher"):
        refused(acting, getattr(w, who), errors.InsufficientPrivilege,
                "INSERT INTO app.notifications (institution_id, user_id, kind, title, unique_key) "
                "VALUES (%s, %s, 'x', 'x', 'x')", (w.a, w.s1))
    refused(acting, w.teacher, errors.InsufficientPrivilege,
            "SELECT app.notify_student(%s, 'x', %s, 'x', 'x', '/x', 'x')", (w.s1, w.c1))


def test_only_departed_students_can_be_erased(acting, root, w):
    erase = "SELECT app.erase_private_study(%s)"
    for who in (None, w.admin, w.s1):
        refused(acting, who, errors.InsufficientPrivilege, erase, (w.s1,))
    with acting(w.admin) as q:      # an administrator cannot shorten the 90 days
        q("UPDATE app.users SET active = false, deactivated_at = '2020-01-01' WHERE id = %s", (w.s1,))
        q("UPDATE app.users SET deactivated_at = '2020-01-01' WHERE id = %s", (w.s1,))
        assert q("SELECT deactivated_at > now() - interval '1 day' AS new FROM app.users "
                 "WHERE id = %s", (w.s1,)).fetchone()["new"]
        q("SELECT set_config('app.user_id', '', true)")
        assert not q("SELECT * FROM app.next_departed(0) WHERE student = %s", (w.s1,)).fetchall()
    refused(acting, None, errors.InsufficientPrivilege, erase, (w.s1,))


def test_devices_and_messages_are_protected(acting, w):
    refused(acting, w.s1, errors.InsufficientPrivilege,
            "INSERT INTO app.device_tokens (institution_id, user_id, token) VALUES (%s, %s, 'x')",
            (w.a, w.s1))
    refused(acting, w.teacher, errors.InsufficientPrivilege, "SELECT app.register_device('x')")
    refused(acting, None, errors.InsufficientPrivilege, "SELECT app.register_device('x')")
    for sql in ("SELECT app.make_reminders()", "SELECT * FROM app.waiting_pushes",
                "UPDATE app.notifications SET pushed_at = NULL"):
        refused(acting, w.s1, errors.InsufficientPrivilege, sql)


def test_shared_practice_is_only_for_the_faculty_of_that_course(acting, root, w):
    for function in ("shared_study", "shared_topics"):
        sql = f"SELECT student_id FROM app.{function}(%s)"
        with acting(w.teacher) as q:
            assert [r["student_id"] for r in q(sql, (w.c1,))] == [w.s1]
            assert q(sql, (w.c2,)).fetchall() == []
        for who in OTHERS + ["s1"]:
            if who != "teacher":
                with acting(getattr(w, who)) as q:
                    assert q(sql, (w.c1,)).fetchall() == [], who
        with acting(None) as q:
            assert q(sql, (w.c1,)).fetchall() == []
    root("UPDATE app.study_subjects SET course_id = NULL WHERE id = %s", (w.subject,))
    with acting(w.teacher) as q:
        assert q("SELECT * FROM app.shared_study(%s)", (w.c1,)).fetchall() == []
        assert q("SELECT * FROM app.shared_topics(%s)", (w.c1,)).fetchall() == []
