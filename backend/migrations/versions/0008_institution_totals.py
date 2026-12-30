"""Totals for administrators. Private study leaves the database only as a sum over at least
five students, so it can never show what one person did."""
from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade():
    # The last 7 days. Everything is empty when fewer than 5 students studied
    op.execute("""
        CREATE FUNCTION app.study_totals()
        RETURNS TABLE (students bigint, minutes bigint, quizzes bigint)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
            SELECT CASE WHEN count(DISTINCT w.student_id) >= 5 THEN count(DISTINCT w.student_id) END,
                   CASE WHEN count(DISTINCT w.student_id) >= 5 THEN sum(w.minutes) END,
                   CASE WHEN count(DISTINCT w.student_id) >= 5 THEN sum(w.quizzes) END
            FROM (
                SELECT student_id, institution_id, minutes, 0 AS quizzes FROM app.study_sessions
                WHERE status = 'done' AND completed_at > now() - interval '7 days'
                UNION ALL
                SELECT a.student_id, a.institution_id, 0, 1
                FROM app.quiz_attempts a JOIN app.quizzes q ON q.id = a.quiz_id
                WHERE q.kind = 'practice' AND a.submitted_at > now() - interval '7 days') w
            JOIN app.users u ON u.id = w.student_id AND u.active
            WHERE app.my_role() = 'admin' AND w.institution_id = app.my_institution()
        $$""")

    # Administrators may already read these results. One check here replaces one for every row
    op.execute("""
        CREATE FUNCTION app.class_quiz_totals()
        RETURNS TABLE (course_id bigint, students bigint, results bigint, percents numeric)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
            SELECT q.course_id, count(DISTINCT a.student_id), count(*),
                   sum(100.0 * a.score / a.total)
            FROM app.quizzes q JOIN app.quiz_attempts a ON a.quiz_id = q.id
            WHERE q.kind = 'class' AND app.my_role() = 'admin'
                AND q.institution_id = app.my_institution()
            GROUP BY q.course_id
        $$""")
    # The same access as before. app.teaches() and app.studies() are slow on thousands of rows,
    # and only ever true for faculty and students. A quick look at the role now comes first
    faculty = "(SELECT app.my_role()) = 'faculty' AND "
    student = "(SELECT app.my_role()) = 'student' AND "
    here = "institution_id = (SELECT app.my_institution()) AND "
    for table in ("exams", "exam_marks", "assignments", "assignment_submissions"):
        op.execute(f"ALTER POLICY faculty ON app.{table} "
                   f"USING ({faculty}{here}app.teaches(course_id))")
    for table in ("exams", "assignments"):
        op.execute(f"ALTER POLICY students ON app.{table} USING ({student}app.studies(course_id))")
    op.execute("ALTER POLICY members ON app.courses "
               f"USING (({faculty}app.teaches(id)) OR ({student}app.studies(id)))")
    op.execute("ALTER POLICY members ON app.enrolments "
               f"USING (student_id = (SELECT app.me()) OR ({faculty}app.teaches(course_id)))")
    op.execute("ALTER POLICY my_students ON app.users "
               f"USING ({faculty}role = 'student' AND {here}app.teaches_student(id))")
    op.execute("ALTER POLICY my_students ON app.student_profiles "
               f"USING ({faculty}{here}app.teaches_student(user_id))")

    for function in ("study_totals()", "class_quiz_totals()"):
        op.execute(f"REVOKE ALL ON FUNCTION app.{function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION app.{function} TO app_backend")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
