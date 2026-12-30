"""Notifications for students, written by the database itself at the moment something is
published. They never contain marks or feedback, because later they may show on a locked screen."""
from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade():
    # People only read their notifications. They cannot write or reword them
    op.execute("REVOKE INSERT, UPDATE ON app.notifications FROM app_backend")
    op.execute("GRANT UPDATE (read_at) ON app.notifications TO app_backend")

    # The unique key stops the same news from arriving twice
    op.execute("""
        CREATE FUNCTION app.notify_student(student bigint, news text, course bigint, title text,
                                           details text, link text, key text) RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = '' AS $$
            INSERT INTO app.notifications (institution_id, user_id, kind, title, body, link, unique_key)
            SELECT u.institution_id, u.id, news, title,
                   concat_ws(' · ', c.code, nullif(details, '')), link, key
            FROM app.users u JOIN app.courses c ON c.id = course
            WHERE u.id = student AND u.active
            ON CONFLICT (user_id, unique_key) DO NOTHING
        $$""")
    # India time, as everywhere in the app
    op.execute("""
        CREATE FUNCTION app.india_time(moment timestamptz) RETURNS text
        LANGUAGE sql STABLE SET search_path = '' AS $$
            SELECT to_char(moment AT TIME ZONE interval '5 hours 30 minutes', 'FMDD Mon, HH24:MI')
        $$""")

    op.execute("""
        CREATE FUNCTION app.notify_assignment() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                DELETE FROM app.notifications WHERE unique_key = 'assignment:' || OLD.id;
            ELSIF NEW.due_at > now() THEN       -- an old one entered later is not news
                PERFORM app.notify_student(student_id, 'assignment', NEW.course_id,
                    'New assignment: ' || NEW.title,
                    'due ' || app.india_time(NEW.due_at),
                    '/marks', 'assignment:' || NEW.id)
                FROM app.enrolments WHERE course_id = NEW.course_id;
            END IF;
            RETURN NULL;
        END $$""")
    op.execute("CREATE TRIGGER notify AFTER INSERT OR DELETE ON app.assignments "
               "FOR EACH ROW EXECUTE FUNCTION app.notify_assignment()")

    op.execute("""
        CREATE FUNCTION app.notify_quiz() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            quiz text := replace(OLD.id::text, '-', '');
            open_key text := 'quiz:' || quiz;
            result_key text := 'quiz-result:' || quiz;
        BEGIN
            IF TG_OP = 'DELETE' OR NEW.status = 'draft' THEN
                DELETE FROM app.notifications WHERE unique_key IN (open_key, result_key);
            ELSIF NEW.status = 'open' AND OLD.status <> 'open' THEN
                PERFORM app.notify_student(student_id, 'quiz', NEW.course_id,
                    'New class quiz: ' || NEW.topic,
                    concat_ws(', ',
                        CASE WHEN NEW.opens_at > now() THEN
                            'opens ' || app.india_time(NEW.opens_at) END,
                        'closes ' || app.india_time(NEW.closes_at)),
                    '/class-quiz?id=' || quiz, open_key)
                FROM app.enrolments WHERE course_id = NEW.course_id;
            END IF;
            IF TG_OP = 'UPDATE' AND NEW.results_released <> OLD.results_released THEN
                IF NEW.results_released THEN
                    PERFORM app.notify_student(student_id, 'result', NEW.course_id,
                        'Your class quiz result is available: ' || NEW.topic, NULL,
                        '/class-quiz?id=' || quiz, result_key)
                    FROM app.quiz_attempts WHERE quiz_id = NEW.id;
                ELSE
                    DELETE FROM app.notifications WHERE unique_key = result_key;
                END IF;
            END IF;
            RETURN NULL;
        END $$""")
    op.execute("CREATE TRIGGER notify_change AFTER UPDATE OF status, results_released ON app.quizzes "
               "FOR EACH ROW WHEN (NEW.kind = 'class') EXECUTE FUNCTION app.notify_quiz()")
    op.execute("CREATE TRIGGER notify_delete AFTER DELETE ON app.quizzes "
               "FOR EACH ROW WHEN (OLD.kind = 'class') EXECUTE FUNCTION app.notify_quiz()")

    # Exam marks and hand-ins. What is hidden again also disappears from the list
    op.execute("""
        CREATE FUNCTION app.notify_result() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            before jsonb := CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) END;
            after jsonb := CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) END;
            row jsonb := coalesce(after, before);
            was boolean := coalesce((before ->> 'published')::boolean, false);
            is_now boolean := coalesce((after ->> 'published')::boolean, false);
            name text;
            key text;
        BEGIN
            IF TG_TABLE_NAME = 'exam_marks' THEN
                SELECT e.name INTO name FROM app.exams e WHERE e.id = (row ->> 'exam_id')::bigint;
                key := 'exam-result:' || (row ->> 'exam_id');
            ELSE
                SELECT a.title INTO name FROM app.assignments a
                WHERE a.id = (row ->> 'assignment_id')::bigint;
                key := 'assignment-result:' || (row ->> 'assignment_id');
            END IF;
            IF was AND NOT is_now THEN
                DELETE FROM app.notifications WHERE user_id = (row ->> 'student_id')::bigint
                    AND (unique_key = key OR starts_with(unique_key, key || ':'));
            ELSIF is_now AND NOT was THEN
                PERFORM app.notify_student((row ->> 'student_id')::bigint, 'result',
                    (row ->> 'course_id')::bigint, 'Your result is available: ' || name, NULL,
                    '/marks', key);
            ELSIF is_now AND (before -> 'marks', before -> 'absent', before -> 'feedback')
                    IS DISTINCT FROM (after -> 'marks', after -> 'absent', after -> 'feedback') THEN
                PERFORM app.notify_student((row ->> 'student_id')::bigint, 'result',
                    (row ->> 'course_id')::bigint, 'Your result was changed: ' || name, NULL,
                    '/marks', key || ':' || extract(epoch FROM clock_timestamp()));
            END IF;
            RETURN NULL;
        END $$""")
    for table in ("exam_marks", "assignment_submissions"):
        op.execute(f"CREATE TRIGGER notify AFTER INSERT OR UPDATE OR DELETE ON app.{table} "
                   "FOR EACH ROW EXECUTE FUNCTION app.notify_result()")
    op.execute("CREATE INDEX ON app.notifications (unique_key)")

    # Only the triggers use these
    for function in ("notify_student(bigint, text, bigint, text, text, text, text)",
                     "india_time(timestamptz)", "notify_assignment()", "notify_quiz()",
                     "notify_result()"):
        op.execute(f"REVOKE ALL ON FUNCTION app.{function} FROM PUBLIC")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
