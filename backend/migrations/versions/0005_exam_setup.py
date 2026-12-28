"""Administrators set up each course's exams: any type, with its maximum marks. Faculty enter
the marks."""
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade():
    op.execute("ALTER TABLE app.exams DROP CONSTRAINT exams_type_check, "
               "ADD CHECK (type <> '' AND length(type) <= 50)")
    op.execute("DROP POLICY faculty ON app.exams")
    op.execute("DROP POLICY admin_view ON app.exams")
    op.execute("""
        CREATE POLICY faculty ON app.exams FOR SELECT TO app_backend
            USING (institution_id = (SELECT app.my_institution()) AND app.teaches(course_id))""")
    op.execute("""
        CREATE POLICY admin ON app.exams FOR ALL TO app_backend
            USING ((SELECT app.my_role()) = 'admin'
                   AND institution_id = (SELECT app.my_institution()))
            WITH CHECK ((SELECT app.my_role()) = 'admin'
                        AND institution_id = (SELECT app.my_institution()))""")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
