"""Class quizzes: scored by the database, and fixed once a class can see them."""
from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade():
    # Answers may be shown only when nobody can hand in any more
    op.execute("ALTER TABLE app.quizzes ADD CONSTRAINT released_after_closing "
               "CHECK (NOT results_released OR status = 'closed')")

    op.execute("""
        CREATE FUNCTION app.check_quiz_draft() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            changed jsonb := coalesce(to_jsonb(NEW), to_jsonb(OLD));
            quiz uuid;
        BEGIN
            IF TG_TABLE_NAME = 'quiz_questions' THEN
                quiz := (changed ->> 'quiz_id')::uuid;
            ELSE
                SELECT quiz_id INTO quiz FROM app.quiz_questions
                WHERE id = (changed ->> 'question_id')::bigint;
            END IF;
            -- Setup scripts act for nobody. A quiz that is being deleted is already gone here
            IF app.me() IS NOT NULL AND EXISTS (
                    SELECT 1 FROM app.quizzes
                    WHERE id = quiz AND kind = 'class' AND status <> 'draft') THEN
                RAISE EXCEPTION 'Questions can be changed only in a draft'
                    USING ERRCODE = 'check_violation';
            END IF;
            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;
            RETURN NEW;
        END $$""")
    op.execute("REVOKE ALL ON FUNCTION app.check_quiz_draft() FROM PUBLIC")
    for table in ("quiz_questions", "quiz_answer_keys"):
        op.execute(f"CREATE TRIGGER check_draft BEFORE INSERT OR UPDATE OR DELETE ON app.{table} "
                   "FOR EACH ROW EXECUTE FUNCTION app.check_quiz_draft()")

    op.execute("""
        CREATE FUNCTION app.check_back_to_draft() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM app.quiz_attempts WHERE quiz_id = NEW.id) THEN
                RAISE EXCEPTION 'Someone has already handed in this quiz'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$""")
    op.execute("REVOKE ALL ON FUNCTION app.check_back_to_draft() FROM PUBLIC")
    op.execute("CREATE TRIGGER check_back_to_draft BEFORE UPDATE OF status ON app.quizzes "
               "FOR EACH ROW WHEN (NEW.status = 'draft' AND OLD.status <> 'draft') "
               "EXECUTE FUNCTION app.check_back_to_draft()")

    # As with exam marks: someone with results in a course stays in it
    op.execute("""
        CREATE FUNCTION app.check_quiz_results() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM app.quiz_attempts a JOIN app.quizzes q ON q.id = a.quiz_id
                       WHERE a.student_id = OLD.student_id AND q.course_id = OLD.course_id) THEN
                RAISE EXCEPTION 'This student has quiz results in the course'
                    USING ERRCODE = 'foreign_key_violation';
            END IF;
            RETURN OLD;
        END $$""")
    op.execute("REVOKE ALL ON FUNCTION app.check_quiz_results() FROM PUBLIC")
    op.execute("CREATE TRIGGER check_quiz_results BEFORE DELETE ON app.enrolments "
               "FOR EACH ROW EXECUTE FUNCTION app.check_quiz_results()")

    # Students cannot read their score before the release, but may know that they handed in
    op.execute("""
        CREATE FUNCTION app.handed_in_at(quiz uuid) RETURNS timestamptz
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
            SELECT submitted_at FROM app.quiz_attempts
            WHERE quiz_id = quiz AND student_id = app.me()
        $$""")

    # The only way to hand in. The score never passes through the API
    op.execute("""
        CREATE FUNCTION app.submit_class_quiz(quiz uuid, answers jsonb) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            found app.quizzes;
            questions integer;
            wrong integer;
            attempt bigint;
        BEGIN
            -- Waits for a colleague who is closing the quiz at this moment
            SELECT * INTO found FROM app.quizzes WHERE id = quiz AND kind = 'class' FOR SHARE;
            -- Two minutes extra, because a sleeping server takes a minute to wake
            IF found.id IS NULL OR found.status <> 'open' OR NOT app.studies(found.course_id)
                    OR found.opens_at > now()
                    OR found.closes_at + interval '2 minutes' <= now() THEN
                RAISE EXCEPTION 'This quiz is not open' USING ERRCODE = 'insufficient_privilege';
            END IF;
            SELECT count(*), count(*) FILTER (
                WHERE jsonb_typeof(answers -> (position - 1)) <> 'null'
                    AND NOT options @> jsonb_build_array(answers -> (position - 1)))
                INTO questions, wrong
                FROM app.quiz_questions WHERE quiz_id = found.id;
            IF questions = 0 OR wrong > 0 OR jsonb_array_length(answers) <> questions THEN
                RAISE EXCEPTION 'The answers do not fit the questions'
                    USING ERRCODE = 'check_violation';
            END IF;

            INSERT INTO app.quiz_attempts (institution_id, quiz_id, student_id, score, total)
                SELECT found.institution_id, found.id, app.me(),
                       count(*) FILTER (WHERE answers ->> (q.position - 1) = k.answer), count(*)
                FROM app.quiz_questions q JOIN app.quiz_answer_keys k ON k.question_id = q.id
                WHERE q.quiz_id = found.id
                RETURNING id INTO attempt;
            INSERT INTO app.attempt_answers (institution_id, attempt_id, student_id, position,
                                             question, given_answer, correct_answer, is_correct)
                SELECT found.institution_id, attempt, app.me(), q.position, q.question,
                       answers ->> (q.position - 1), k.answer,
                       coalesce(answers ->> (q.position - 1) = k.answer, false)
                FROM app.quiz_questions q JOIN app.quiz_answer_keys k ON k.question_id = q.id
                WHERE q.quiz_id = found.id;
        END $$""")
    for function in ("handed_in_at(uuid)", "submit_class_quiz(uuid, jsonb)"):
        op.execute(f"REVOKE ALL ON FUNCTION app.{function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION app.{function} TO app_backend")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
