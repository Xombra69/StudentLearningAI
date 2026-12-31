"""Faculty mark handed-in files with ticks, crosses and notes, and students hear about a later deadline.

The marks have a table of their own, so that a student cannot see them before the result is published."""
from alembic import op

revision = "0019"
down_revision = "0018"


def upgrade():
    op.execute("""
        CREATE TABLE app.file_annotations (
            file_id uuid PRIMARY KEY REFERENCES app.submission_files ON DELETE CASCADE,
            institution_id bigint NOT NULL REFERENCES app.institutions,
            items jsonb NOT NULL CHECK (jsonb_typeof(items) = 'array'),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )""")
    op.execute("CREATE TRIGGER touch BEFORE UPDATE ON app.file_annotations "
               "FOR EACH ROW EXECUTE FUNCTION app.touch()")
    op.execute("CREATE TRIGGER keep_file BEFORE UPDATE ON app.file_annotations FOR EACH ROW "
               "EXECUTE FUNCTION app.fixed_columns('institution_id', 'file_id')")
    op.execute("ALTER TABLE app.file_annotations ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON app.file_annotations FROM PUBLIC")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON app.file_annotations TO app_backend")
    rule = ("institution_id = (SELECT app.my_institution()) AND EXISTS (SELECT 1 "
            "FROM app.submission_files f WHERE f.id = file_id AND app.teaches(f.course_id))")
    op.execute(f"CREATE POLICY faculty ON app.file_annotations FOR ALL TO app_backend "
               f"USING ({rule}) WITH CHECK ({rule})")
    op.execute("""
        CREATE POLICY own_published ON app.file_annotations FOR SELECT TO app_backend
        USING (EXISTS (SELECT 1 FROM app.submission_files f JOIN app.assignment_submissions s
                           ON s.assignment_id = f.assignment_id AND s.student_id = f.student_id
                       WHERE f.id = file_id AND f.student_id = (SELECT app.me()) AND s.published))""")

    op.execute("""
        CREATE FUNCTION app.notify_extension() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                DELETE FROM app.notifications
                    WHERE starts_with(unique_key, 'assignment-extended:' || OLD.id || ':');
            ELSIF NEW.due_at > OLD.due_at AND NEW.due_at > now() THEN
                PERFORM app.notify_student(e.student_id, 'assignment', NEW.course_id,
                    'More time: ' || NEW.title, 'now due ' || app.india_time(NEW.due_at),
                    '/my-assignments?id=' || NEW.id,
                    'assignment-extended:' || NEW.id || ':' || extract(epoch FROM NEW.due_at)::bigint)
                FROM app.enrolments e WHERE e.course_id = NEW.course_id
                    AND NOT EXISTS (SELECT 1 FROM app.assignment_submissions s
                                    WHERE s.assignment_id = NEW.id AND s.student_id = e.student_id
                                        AND (s.published OR s.marks IS NOT NULL));
            END IF;
            RETURN NULL;
        END $$""")
    op.execute("REVOKE ALL ON FUNCTION app.notify_extension() FROM PUBLIC")
    op.execute("CREATE TRIGGER notify_extension AFTER UPDATE OF due_at OR DELETE ON app.assignments "
               "FOR EACH ROW EXECUTE FUNCTION app.notify_extension()")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
