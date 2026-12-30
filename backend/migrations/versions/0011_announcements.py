"""Announcements to a course or to the whole college, with a notification for every student.

A course_id of NULL means the whole college. Only administrators may write those."""
from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade():
    op.execute("ALTER TABLE app.announcements ALTER course_id DROP NOT NULL")
    op.execute("ALTER TABLE app.announcements ADD author_name text NOT NULL DEFAULT ''")
    op.execute("UPDATE app.announcements a SET author_name = u.name FROM app.users u "
               "WHERE u.id = a.author_id")
    op.execute("CREATE INDEX ON app.announcements (institution_id, id)")
    # What students were told is not reworded afterwards. It can be removed and posted again
    op.execute("REVOKE UPDATE ON app.announcements FROM app_backend")

    op.execute("DROP POLICY admin_view ON app.announcements")
    op.execute("""
        CREATE POLICY admin ON app.announcements FOR ALL TO app_backend
            USING ((SELECT app.my_role()) = 'admin'
                   AND institution_id = (SELECT app.my_institution()))
            WITH CHECK ((SELECT app.my_role()) = 'admin'
                        AND institution_id = (SELECT app.my_institution()))""")
    op.execute("""
        CREATE POLICY everyone ON app.announcements FOR SELECT TO app_backend
            USING (course_id IS NULL AND institution_id = (SELECT app.my_institution()))""")

    # Students cannot read the accounts of faculty, so the name is kept with the text
    op.execute("""
        CREATE FUNCTION app.sign_announcement() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            SELECT name INTO NEW.author_name FROM app.users WHERE id = NEW.author_id;
            RETURN NEW;
        END $$""")
    op.execute("CREATE TRIGGER sign BEFORE INSERT ON app.announcements "
               "FOR EACH ROW EXECUTE FUNCTION app.sign_announcement()")

    op.execute("""
        CREATE FUNCTION app.notify_announcement() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                DELETE FROM app.notifications WHERE unique_key = 'announcement:' || OLD.id;
                RETURN NULL;
            END IF;
            INSERT INTO app.notifications (institution_id, user_id, kind, title, body, link,
                                           unique_key)
                SELECT u.institution_id, u.id, 'announcement', 'Announcement: ' || NEW.title,
                       coalesce((SELECT code FROM app.courses WHERE id = NEW.course_id),
                                'Whole college') || ' · ' || NEW.author_name,
                       '/announcements', 'announcement:' || NEW.id
                FROM app.users u
                WHERE u.institution_id = NEW.institution_id AND u.role = 'student' AND u.active
                    AND (NEW.course_id IS NULL OR EXISTS (
                        SELECT 1 FROM app.enrolments e
                        WHERE e.course_id = NEW.course_id AND e.student_id = u.id))
                ON CONFLICT (user_id, unique_key) DO NOTHING;
            RETURN NULL;
        END $$""")
    op.execute("CREATE TRIGGER notify AFTER INSERT OR DELETE ON app.announcements "
               "FOR EACH ROW EXECUTE FUNCTION app.notify_announcement()")
    for function in ("sign_announcement()", "notify_announcement()"):
        op.execute(f"REVOKE ALL ON FUNCTION app.{function} FROM PUBLIC")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
