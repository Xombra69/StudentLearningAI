"""A student may link a private subject to a course they take. The faculty of that course then
see the practice results of that subject by topic, and a summary of the last 7 days.

Only these totals leave the private tables: never a question, an answer, a file, a note, a
chat or a subject's name. Unlinking, or leaving the course, stops it at once."""
from alembic import op

revision = "0013"
down_revision = "0012"

FUNCTIONS = ("shared_study(bigint)", "shared_topics(bigint)")


def upgrade():
    op.execute("CREATE INDEX ON app.study_subjects (course_id)")

    # Every active student who shares, also when they did nothing. A session is missed when its
    # time is over and it was not done, as on the student's own pages
    op.execute("""
        CREATE FUNCTION app.shared_study(course bigint)
        RETURNS TABLE (student_id bigint, minutes bigint, days bigint, missed bigint, quizzes bigint)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
            SELECT l.student_id, coalesce(s.minutes, 0), coalesce(s.days, 0),
                   coalesce(s.missed, 0), coalesce(p.quizzes, 0)
            FROM (SELECT DISTINCT b.student_id
                  FROM app.study_subjects b
                  JOIN app.users u ON u.id = b.student_id AND u.active
                  WHERE b.course_id = course) l
            LEFT JOIN LATERAL (
                SELECT sum(x.minutes) FILTER (WHERE x.completed_at > now() - interval '7 days')
                           AS minutes,
                       count(DISTINCT (x.completed_at
                           AT TIME ZONE interval '5 hours 30 minutes')::date)
                           FILTER (WHERE x.completed_at > now() - interval '7 days') AS days,
                       count(*) FILTER (WHERE x.status = 'planned'
                           AND x.starts_at > now() - interval '7 days'
                           AND x.starts_at + x.minutes * interval '1 minute' < now()) AS missed
                FROM app.study_sessions x JOIN app.tasks t ON t.id = x.task_id
                JOIN app.study_subjects b ON b.id = t.subject_id
                WHERE b.course_id = course AND x.student_id = l.student_id) s ON true
            LEFT JOIN LATERAL (
                SELECT count(*) AS quizzes FROM app.quiz_attempts a
                JOIN app.quizzes q ON q.id = a.quiz_id AND q.kind = 'practice'
                JOIN app.study_subjects b ON b.id = q.subject_id
                WHERE b.course_id = course AND a.student_id = l.student_id
                    AND a.submitted_at > now() - interval '7 days') p ON true
            WHERE app.teaches(course)
        $$""")

    # Topics are matched without looking at capital letters, and shown as last
    # written, as on the Progress page
    op.execute("""
        CREATE FUNCTION app.shared_topics(course bigint)
        RETURNS TABLE (student_id bigint, topic text, correct bigint, total bigint, quizzes bigint)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
            SELECT a.student_id, (array_agg(q.topic ORDER BY a.id DESC))[1],
                   sum(a.score), sum(a.total), count(*)
            FROM app.study_subjects b
            JOIN app.quizzes q ON q.subject_id = b.id AND q.kind = 'practice'
            JOIN app.quiz_attempts a ON a.quiz_id = q.id AND a.student_id = b.student_id
            JOIN app.users u ON u.id = b.student_id AND u.active
            WHERE b.course_id = course AND app.teaches(course)
            GROUP BY a.student_id, lower(q.topic)
        $$""")
    for function in FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION app.{function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION app.{function} TO app_backend")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
