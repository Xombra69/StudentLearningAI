"""A leaderboard for each subject, among the students who chose to join. Nobody has at first.

The function is the only way to see anything of a classmate: a name, a picture and the points.
Correct answers count only after the results of the quiz were released, and work on paper only
after it was published. Otherwise the points would tell a student what faculty have not yet."""
from alembic import op

revision = "0020"
down_revision = "0019"


def upgrade():
    op.execute("ALTER TABLE app.student_profiles ADD leaderboard boolean NOT NULL DEFAULT false")
    op.execute("""
        CREATE FUNCTION app.leaderboards()
        RETURNS TABLE (course_id bigint, me boolean, name text, avatar text, place bigint,
                       members bigint, points bigint, quizzes bigint, work bigint, streak bigint)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
            WITH member AS (
                -- The asker, and if they joined, everyone else who did
                SELECT e.course_id, u.id, u.name, p.avatar, my.leaderboard AS joined
                FROM app.student_profiles my
                JOIN app.enrolments mine ON mine.student_id = my.user_id
                JOIN app.enrolments e ON e.course_id = mine.course_id
                JOIN app.users u ON u.id = e.student_id AND u.active
                JOIN app.student_profiles p ON p.user_id = u.id
                WHERE my.user_id = (SELECT app.me())
                    AND (u.id = my.user_id OR (my.leaderboard AND p.leaderboard))
            ), quiz AS (
                SELECT q.course_id, a.student_id,
                       sum(10 + CASE WHEN q.results_released THEN 2 * a.score ELSE 0 END) AS points
                FROM app.quizzes q JOIN app.quiz_attempts a ON a.quiz_id = q.id
                WHERE q.kind = 'class' AND q.course_id IN (SELECT m.course_id FROM member m)
                GROUP BY q.course_id, a.student_id
            ), work AS (
                SELECT s.course_id, s.student_id, 10 * count(*) AS points
                FROM app.assignment_submissions s
                WHERE s.course_id IN (SELECT m.course_id FROM member m)
                    AND s.submitted_at IS NOT NULL
                    AND (s.published OR EXISTS (
                        SELECT 1 FROM app.submission_files f
                        WHERE f.assignment_id = s.assignment_id AND f.student_id = s.student_id))
                GROUP BY s.course_id, s.student_id
            ), active AS (
                SELECT DISTINCT d.student_id,
                       (d.moment AT TIME ZONE interval '5 hours 30 minutes')::date AS day
                FROM (SELECT a.student_id, a.submitted_at AS moment FROM app.quiz_attempts a
                      UNION ALL SELECT f.student_id, f.created_at FROM app.submission_files f) d
                WHERE d.student_id IN (SELECT m.id FROM member m)
            ), run AS (
                -- Days in a row have the same first day when their number is taken away
                SELECT r.student_id, count(*) AS days, max(r.day) AS last
                FROM (SELECT a.student_id, a.day,
                             a.day - (row_number() OVER (PARTITION BY a.student_id ORDER BY a.day))::int
                                 AS start
                      FROM active a) r
                GROUP BY r.student_id, r.start
            ), total AS (
                SELECT m.*, coalesce(q.points, 0) AS quizzes, coalesce(w.points, 0) AS work,
                       2 * least(coalesce(r.days, 0), 10) AS streak
                FROM member m
                LEFT JOIN quiz q ON q.course_id = m.course_id AND q.student_id = m.id
                LEFT JOIN work w ON w.course_id = m.course_id AND w.student_id = m.id
                LEFT JOIN run r ON r.student_id = m.id
                    AND r.last >= (now() AT TIME ZONE interval '5 hours 30 minutes')::date - 1
            ), ranked AS (
                SELECT t.*, t.quizzes + t.work + t.streak AS points,
                       rank() OVER (PARTITION BY t.course_id
                                    ORDER BY t.quizzes + t.work + t.streak DESC) AS place,
                       count(*) OVER (PARTITION BY t.course_id) AS members
                FROM total t
            )
            -- Only the first ten are named. What the points are made of is for the student alone
            SELECT r.course_id, r.id = app.me(), r.name, r.avatar,
                   CASE WHEN r.joined THEN r.place END, CASE WHEN r.joined THEN r.members END,
                   r.points::bigint,
                   CASE WHEN r.id = app.me() THEN r.quizzes::bigint END,
                   CASE WHEN r.id = app.me() THEN r.work::bigint END,
                   CASE WHEN r.id = app.me() THEN r.streak::bigint END
            FROM ranked r WHERE r.place <= 10 OR r.id = app.me()
            ORDER BY r.course_id, r.place, lower(r.name), r.id
        $$""")
    op.execute("REVOKE ALL ON FUNCTION app.leaderboards() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.leaderboards() TO app_backend")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
