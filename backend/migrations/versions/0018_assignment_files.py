"""Faculty attach the questions of an assignment as files, and the students of the course open them."""
from alembic import op

revision = "0018"
down_revision = "0017"


def upgrade():
    op.execute("""
        CREATE TABLE app.assignment_files (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            institution_id bigint NOT NULL REFERENCES app.institutions,
            assignment_id bigint NOT NULL,
            course_id bigint NOT NULL,
            position bigint GENERATED ALWAYS AS IDENTITY,       -- in the order they were added
            name text NOT NULL CHECK (name <> ''),
            kind text NOT NULL CHECK (kind IN ('jpg', 'png', 'pdf', 'docx')),
            size integer NOT NULL CHECK (size > 0),
            storage_path text NOT NULL UNIQUE,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (assignment_id, course_id)
                REFERENCES app.assignments (id, course_id) ON DELETE CASCADE,
            FOREIGN KEY (institution_id, course_id) REFERENCES app.courses (institution_id, id)
        )""")
    op.execute("CREATE INDEX ON app.assignment_files (assignment_id)")
    op.execute("CREATE TRIGGER touch BEFORE UPDATE ON app.assignment_files "
               "FOR EACH ROW EXECUTE FUNCTION app.touch()")
    op.execute("ALTER TABLE app.assignment_files ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON app.assignment_files FROM PUBLIC")
    op.execute("GRANT SELECT, INSERT, DELETE ON app.assignment_files TO app_backend")
    rule = "institution_id = (SELECT app.my_institution()) AND app.teaches(course_id)"
    op.execute(f"CREATE POLICY faculty ON app.assignment_files FOR ALL TO app_backend "
               f"USING ({rule}) WITH CHECK ({rule})")
    op.execute("CREATE POLICY students ON app.assignment_files FOR SELECT TO app_backend "
               "USING (app.studies(course_id))")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
