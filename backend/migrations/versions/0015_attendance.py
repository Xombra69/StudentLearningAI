"""Class attendance: one record for each student and day, entered by the faculty of the course.

It follows the same rules as exam marks. A student sees only their own, as soon as it is saved.
Only corrections go into the activity log: a first entry already keeps who made it and when,
and logging it too would add a line for every student on every day."""
from alembic import op

revision = "0015"
down_revision = "0014"

MINE = "institution_id = (SELECT app.my_institution())"


def upgrade():
    op.execute("""
        CREATE TABLE app.attendance (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            institution_id bigint NOT NULL,
            course_id bigint NOT NULL,
            student_id bigint NOT NULL,
            day date NOT NULL,
            present boolean NOT NULL,
            entered_by bigint NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (course_id, day, student_id),
            -- As with marks, a student with records cannot be removed from the course
            FOREIGN KEY (institution_id, course_id, student_id)
                REFERENCES app.enrolments (institution_id, course_id, student_id),
            FOREIGN KEY (institution_id, entered_by) REFERENCES app.users (institution_id, id)
        )""")
    op.execute("CREATE INDEX ON app.attendance (student_id)")

    for trigger in (
            "touch BEFORE UPDATE ON app.attendance FOR EACH ROW EXECUTE FUNCTION app.touch()",
            "keep_place BEFORE UPDATE ON app.attendance FOR EACH ROW EXECUTE FUNCTION "
            "app.fixed_columns('institution_id', 'course_id', 'student_id', 'day')",
            "check_signature BEFORE INSERT OR UPDATE ON app.attendance FOR EACH ROW "
            "EXECUTE FUNCTION app.check_signature('entered_by')",
            "write_audit AFTER UPDATE OR DELETE ON app.attendance FOR EACH ROW "
            "EXECUTE FUNCTION app.write_audit()"):
        op.execute(f"CREATE TRIGGER {trigger}")

    op.execute("ALTER TABLE app.attendance ENABLE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY faculty ON app.attendance FOR ALL TO app_backend
        USING ({MINE} AND app.teaches(course_id)) WITH CHECK ({MINE} AND app.teaches(course_id))""")
    op.execute(f"""CREATE POLICY admin_view ON app.attendance FOR SELECT TO app_backend
        USING ((SELECT app.my_role()) = 'admin' AND {MINE})""")
    op.execute("""CREATE POLICY own ON app.attendance FOR SELECT TO app_backend
        USING (student_id = (SELECT app.me()))""")
    op.execute("REVOKE ALL ON app.attendance FROM PUBLIC")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON app.attendance TO app_backend")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
