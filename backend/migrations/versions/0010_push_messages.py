"""Push messages to phones and computers, and reminders that depend on the time.

scripts/setup_reminders.py makes the database call make_reminders() every five minutes."""
from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade():
    op.execute("ALTER TABLE app.notifications ADD pushed_at timestamptz")
    op.execute("UPDATE app.notifications SET pushed_at = now()")        # old news is not sent
    op.execute("CREATE INDEX ON app.notifications (created_at) WHERE pushed_at IS NULL")
    op.execute("COMMENT ON COLUMN app.device_tokens.token IS 'Firebase installation ID'")

    # A browser belongs to whoever turned messages on last
    op.execute("""
        CREATE FUNCTION app.register_device(device text) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            IF app.my_role() IS DISTINCT FROM 'student' THEN
                RAISE EXCEPTION 'Only students get messages' USING ERRCODE = 'insufficient_privilege';
            END IF;
            INSERT INTO app.device_tokens (institution_id, user_id, token)
                VALUES (app.my_institution(), app.me(), device)
                ON CONFLICT (token) DO NOTHING;
            IF NOT EXISTS (SELECT 1 FROM app.device_tokens
                           WHERE token = device AND user_id = app.me()) THEN
                DELETE FROM app.device_tokens WHERE token = device;
                INSERT INTO app.device_tokens (institution_id, user_id, token)
                    VALUES (app.my_institution(), app.me(), device);
            END IF;
            -- The ten newest are plenty for one person
            DELETE FROM app.device_tokens WHERE user_id = app.me() AND id NOT IN (
                SELECT id FROM app.device_tokens WHERE user_id = app.me() ORDER BY id DESC LIMIT 10);
        END $$""")
    op.execute("""
        CREATE FUNCTION app.forget_device(device text) RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = '' AS $$
            DELETE FROM app.device_tokens WHERE token = device
        $$""")

    # Not yet sent, still fresh, and not already seen on the website. Reminders that the website
    # shows by itself are saved as read at once, which does not count as seen
    op.execute("""
        CREATE VIEW app.waiting_pushes WITH (security_invoker = true) AS
            SELECT n.id FROM app.notifications n JOIN app.users u ON u.id = n.user_id AND u.active
            WHERE n.pushed_at IS NULL
                AND n.created_at > now() - CASE WHEN n.kind = 'session' THEN interval '20 minutes'
                                                ELSE interval '6 hours' END
                AND (n.read_at IS NULL OR n.read_at = n.created_at)
                AND EXISTS (SELECT 1 FROM app.device_tokens d WHERE d.user_id = n.user_id)""")
    op.execute("REVOKE ALL ON app.waiting_pushes FROM PUBLIC")
    # Marked before they are sent, so that a restart can never send one twice
    op.execute("""
        CREATE FUNCTION app.take_pushes(most integer)
        RETURNS TABLE (id bigint, title text, body text, link text, devices text[])
        LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
            UPDATE app.notifications n SET pushed_at = now()
            WHERE n.id IN (SELECT w.id FROM app.notifications w
                           WHERE w.id IN (SELECT p.id FROM app.waiting_pushes p)
                           ORDER BY w.id LIMIT most FOR UPDATE SKIP LOCKED)
            RETURNING n.id, n.title, n.body, n.link,
                (SELECT array_agg(d.token) FROM app.device_tokens d WHERE d.user_id = n.user_id)
        $$""")

    op.execute("""
        CREATE FUNCTION app.make_reminders(moment timestamptz DEFAULT now()) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            india timestamp := moment AT TIME ZONE interval '5 hours 30 minutes';
            tomorrow date := india::date + 1;
        BEGIN
            -- The first session of a block, not each one that follows it after a short break
            INSERT INTO app.notifications (institution_id, user_id, kind, title, link, unique_key,
                                           read_at)
                SELECT s.institution_id, s.student_id, 'session', 'Study session at ' || to_char(
                           s.starts_at AT TIME ZONE interval '5 hours 30 minutes', 'HH24:MI'),
                       '/study', 'session:' || s.id || ':' || extract(epoch FROM s.starts_at), now()
                FROM app.study_sessions s
                WHERE s.status = 'planned'
                    AND s.starts_at > moment AND s.starts_at <= moment + interval '15 minutes'
                    AND EXISTS (SELECT 1 FROM app.device_tokens d WHERE d.user_id = s.student_id)
                    AND NOT EXISTS (SELECT 1 FROM app.study_sessions b
                                    WHERE b.student_id = s.student_id AND b.starts_at < s.starts_at
                                        AND b.starts_at > s.starts_at - interval '1 hour')
                ON CONFLICT (user_id, unique_key) DO NOTHING;

            -- What is due tomorrow, once, in the evening before
            IF extract(hour FROM india) NOT BETWEEN 17 AND 21 THEN
                RETURN;
            END IF;
            INSERT INTO app.notifications (institution_id, user_id, kind, title, link, unique_key,
                                           read_at)
                SELECT t.institution_id, t.student_id, 'due',
                       CASE WHEN count(*) = 1 THEN 'A task is due tomorrow'
                            ELSE count(*) || ' tasks are due tomorrow' END,
                       '/planner', 'due:' || tomorrow, now()
                FROM app.tasks t WHERE t.status = 'pending' AND t.deadline = tomorrow
                    AND EXISTS (SELECT 1 FROM app.device_tokens d WHERE d.user_id = t.student_id)
                GROUP BY t.institution_id, t.student_id
                ON CONFLICT (user_id, unique_key) DO NOTHING;
            INSERT INTO app.notifications (institution_id, user_id, kind, title, body, link,
                                           unique_key)
                SELECT j.institution_id, j.id, 'exam', 'Exam tomorrow: ' || x.name, x.course, x.link,
                       x.key
                FROM (
                    SELECT e.student_id, m.name, c.code AS course, '/marks' AS link,
                           'exam:' || m.id || ':' || tomorrow AS key
                    FROM app.exams m JOIN app.enrolments e ON e.course_id = m.course_id
                    JOIN app.courses c ON c.id = m.course_id WHERE m.exam_date = tomorrow
                    UNION ALL
                    SELECT student_id, name, '', '/subjects', 'subject-exam:' || id || ':' || tomorrow
                    FROM app.study_subjects WHERE exam_date = tomorrow) x
                JOIN app.users j ON j.id = x.student_id AND j.active
                ON CONFLICT (user_id, unique_key) DO NOTHING;
            PERFORM app.notify_student(e.student_id, 'due', a.course_id,
                    'Assignment due tomorrow: ' || a.title, 'due ' || app.india_time(a.due_at),
                    '/marks', 'assignment-due:' || a.id || ':' || tomorrow)
                FROM app.assignments a JOIN app.enrolments e ON e.course_id = a.course_id
                WHERE (a.due_at AT TIME ZONE interval '5 hours 30 minutes')::date = tomorrow
                    AND NOT EXISTS (SELECT 1 FROM app.assignment_submissions s
                                    WHERE s.assignment_id = a.id AND s.student_id = e.student_id
                                        AND s.submitted_at IS NOT NULL);
        END $$""")

    for function in ("register_device(text)", "forget_device(text)", "take_pushes(integer)",
                     "make_reminders(timestamptz)"):
        op.execute(f"REVOKE ALL ON FUNCTION app.{function} FROM PUBLIC")
    for function in ("register_device(text)", "forget_device(text)", "take_pushes(integer)"):
        op.execute(f"GRANT EXECUTE ON FUNCTION app.{function} TO app_backend")
    op.execute("REVOKE INSERT, UPDATE ON app.device_tokens FROM app_backend")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
