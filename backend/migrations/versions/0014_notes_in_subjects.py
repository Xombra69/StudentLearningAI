"""Notes remember their subject, because each subject now has its own page.

The Planner and Study pages are gone, so the reminders about planned sessions and tasks stop.
Exams and assignments still have theirs. No saved task or session is deleted."""
from alembic import op

revision = "0014"
down_revision = "0013"


def upgrade():
    # Deleting a subject keeps its notes, as it does quizzes
    op.execute("""
        ALTER TABLE app.notes ADD subject_id bigint,
            ADD FOREIGN KEY (subject_id, student_id) REFERENCES app.study_subjects (id, student_id)
                ON DELETE SET NULL (subject_id)""")
    op.execute("CREATE INDEX ON app.notes (subject_id)")

    # As in 0010, without the parts for sessions and tasks
    op.execute("""
        CREATE OR REPLACE FUNCTION app.make_reminders(moment timestamptz DEFAULT now()) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            india timestamp := moment AT TIME ZONE interval '5 hours 30 minutes';
            tomorrow date := india::date + 1;
        BEGIN
            -- What is due tomorrow, once, in the evening before
            IF extract(hour FROM india) NOT BETWEEN 17 AND 21 THEN
                RETURN;
            END IF;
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
                    SELECT student_id, name, '', '/notes?subject=' || id,
                           'subject-exam:' || id || ':' || tomorrow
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


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
