"""Test helpers that use the administrator login of the local test database."""
import os

import psycopg
from psycopg.rows import dict_row

_conn = None


def root(sql, params=()):
    """Run SQL without the security rules. Returns the rows, if there are any."""
    global _conn
    if _conn is None:
        assert "@127.0.0.1:" in os.environ["DATABASE_URL"], "Not the local test database"
        _conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row)
    result = _conn.execute(sql, params)
    return result.fetchall() if result.description else []


def empty():
    """Remove every record."""
    tables = [r["tablename"] for r in root(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'app' AND tablename <> 'alembic_version'")]
    # 'replica' switches the links between tables off, so the order does not matter
    root("BEGIN; SET LOCAL session_replication_role = replica; "
         + "; ".join(f"DELETE FROM app.{t}" for t in tables)
         + "; ALTER SEQUENCE app.users_id_seq RESTART; COMMIT")


def add_student(name, course):
    found = root("SELECT id FROM app.institutions") or root(
        "INSERT INTO app.institutions (name) VALUES ('Test') RETURNING id")
    institution = found[0]["id"]
    student = root("INSERT INTO app.users (institution_id, email, name, role) VALUES (%s, "
                   "'student-' || gen_random_uuid() || '@test.invalid', %s, 'student') RETURNING id",
                   (institution, name))[0]["id"]
    root("INSERT INTO app.student_profiles (user_id, institution_id, programme) VALUES (%s, %s, %s)",
         (student, institution, course))
    return student
