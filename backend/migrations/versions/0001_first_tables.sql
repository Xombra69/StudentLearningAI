-- Everything lives in the schema "app", which Supabase's public Data API does not serve.
-- Every table has an institution_id, and links between tables include the institution or
-- the student, so a record can never point to somebody else's record.

CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_backend') THEN
        CREATE ROLE app_backend NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOINHERIT;
    END IF;
END $$;


-- ===== People and courses =====

CREATE TABLE app.institutions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL CHECK (name <> ''),
    time_zone text NOT NULL DEFAULT 'Asia/Kolkata',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.users (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL REFERENCES app.institutions,
    firebase_uid text UNIQUE,
    email text NOT NULL CHECK (email = lower(email) AND email LIKE '%_@_%'),
    name text NOT NULL CHECK (name <> ''),
    role text NOT NULL CHECK (role IN ('student', 'faculty', 'admin')),
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (email),
    UNIQUE (institution_id, id)
);

CREATE TABLE app.student_profiles (
    user_id bigint PRIMARY KEY,
    institution_id bigint NOT NULL,
    roll_number text,
    programme text NOT NULL DEFAULT '',
    year smallint CHECK (year BETWEEN 1 AND 10),
    avatar text NOT NULL DEFAULT 'fox',
    daily_limit smallint NOT NULL DEFAULT 120 CHECK (daily_limit BETWEEN 25 AND 240),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (institution_id, user_id) REFERENCES app.users (institution_id, id),
    UNIQUE (institution_id, user_id),
    UNIQUE (institution_id, roll_number)
);

CREATE TABLE app.faculty_profiles (
    user_id bigint PRIMARY KEY,
    institution_id bigint NOT NULL,
    employee_number text,
    department text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (institution_id, user_id) REFERENCES app.users (institution_id, id),
    UNIQUE (institution_id, user_id),
    UNIQUE (institution_id, employee_number)
);

CREATE TABLE app.courses (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL REFERENCES app.institutions,
    code text NOT NULL CHECK (code <> ''),
    name text NOT NULL CHECK (name <> ''),
    term text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (institution_id, id),
    UNIQUE (institution_id, code, term)
);

CREATE TABLE app.course_faculty (
    course_id bigint NOT NULL,
    faculty_id bigint NOT NULL,
    institution_id bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (course_id, faculty_id),
    FOREIGN KEY (institution_id, course_id) REFERENCES app.courses (institution_id, id),
    FOREIGN KEY (institution_id, faculty_id)
        REFERENCES app.faculty_profiles (institution_id, user_id)
);
CREATE INDEX ON app.course_faculty (faculty_id);

CREATE TABLE app.enrolments (
    course_id bigint NOT NULL,
    student_id bigint NOT NULL,
    institution_id bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (course_id, student_id),
    UNIQUE (institution_id, course_id, student_id),
    FOREIGN KEY (institution_id, course_id) REFERENCES app.courses (institution_id, id),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id)
);
CREATE INDEX ON app.enrolments (student_id);


-- ===== Private study =====

CREATE TABLE app.study_subjects (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    student_id bigint NOT NULL,
    name text NOT NULL CHECK (name <> ''),
    exam_date date,
    course_id bigint,       -- set by the student; shares topic results with that course
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, student_id),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id),
    FOREIGN KEY (course_id, student_id) REFERENCES app.enrolments (course_id, student_id)
        ON DELETE SET NULL (course_id)
);
CREATE UNIQUE INDEX ON app.study_subjects (student_id, lower(name));

CREATE TABLE app.documents (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    student_id bigint NOT NULL,
    subject_id bigint NOT NULL,
    name text NOT NULL CHECK (name <> ''),
    kind text NOT NULL CHECK (kind IN ('pdf', 'docx', 'txt', 'md')),
    size integer NOT NULL CHECK (size >= 0),
    storage_path text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, student_id),
    UNIQUE (subject_id, name),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id),
    FOREIGN KEY (subject_id, student_id) REFERENCES app.study_subjects (id, student_id)
        ON DELETE CASCADE
);
CREATE INDEX ON app.documents (student_id);

CREATE TABLE app.document_chunks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    student_id bigint NOT NULL,
    document_id bigint NOT NULL,
    page integer NOT NULL,
    position integer NOT NULL,
    content text NOT NULL,
    embedding extensions.vector(384) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (document_id, position),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id),
    FOREIGN KEY (document_id, student_id) REFERENCES app.documents (id, student_id)
        ON DELETE CASCADE
);
CREATE INDEX ON app.document_chunks (student_id);

CREATE TABLE app.tasks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    student_id bigint NOT NULL,
    subject_id bigint,
    title text NOT NULL CHECK (title <> ''),
    deadline date NOT NULL,
    start_date date,
    minutes integer NOT NULL CHECK (minutes > 0),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'done')),
    source text CHECK (source IN ('plan', 'revision')),
    topics jsonb CHECK (jsonb_typeof(topics) = 'array'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, student_id),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id),
    FOREIGN KEY (subject_id, student_id) REFERENCES app.study_subjects (id, student_id)
        ON DELETE SET NULL (subject_id)
);
CREATE INDEX ON app.tasks (student_id, status);
CREATE INDEX ON app.tasks (subject_id);

CREATE TABLE app.study_sessions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    student_id bigint NOT NULL,
    task_id bigint NOT NULL,
    starts_at timestamptz NOT NULL,
    minutes integer NOT NULL CHECK (minutes > 0),
    topic text,
    status text NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'done')),
    completed_at timestamptz,       -- empty for sessions finished before 2026-12-28
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (status = 'done' OR completed_at IS NULL),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id),
    FOREIGN KEY (task_id, student_id) REFERENCES app.tasks (id, student_id) ON DELETE CASCADE
);
CREATE INDEX ON app.study_sessions (student_id, starts_at);
CREATE INDEX ON app.study_sessions (task_id);

CREATE TABLE app.notes (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    student_id bigint NOT NULL,
    title text NOT NULL,
    content text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, student_id),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id)
);
CREATE INDEX ON app.notes (student_id);

CREATE TABLE app.note_highlights (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    student_id bigint NOT NULL,
    note_id bigint NOT NULL,
    start_at integer NOT NULL CHECK (start_at >= 0),
    end_at integer NOT NULL,
    style text NOT NULL CHECK (style IN ('yellow', 'green', 'pink', 'underline')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (end_at > start_at),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id),
    FOREIGN KEY (note_id, student_id) REFERENCES app.notes (id, student_id) ON DELETE CASCADE
);
CREATE INDEX ON app.note_highlights (note_id);

CREATE TABLE app.chat_messages (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    student_id bigint NOT NULL,
    role text NOT NULL CHECK (role IN ('user', 'assistant')),
    message text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id)
);
CREATE INDEX ON app.chat_messages (student_id, id);

CREATE TABLE app.asked_questions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    student_id bigint NOT NULL,
    topic text NOT NULL,
    question text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id)
);
CREATE INDEX ON app.asked_questions (student_id, lower(topic));


-- ===== Official academic records =====

CREATE TABLE app.exams (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    course_id bigint NOT NULL,
    name text NOT NULL CHECK (name <> ''),
    type text NOT NULL CHECK (type IN ('written', 'practical', 'internal')),
    exam_date date,
    max_marks numeric(6, 2) NOT NULL CHECK (max_marks > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, course_id),
    UNIQUE (course_id, name),
    FOREIGN KEY (institution_id, course_id) REFERENCES app.courses (institution_id, id)
);

CREATE TABLE app.exam_marks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    exam_id bigint NOT NULL,
    course_id bigint NOT NULL,
    student_id bigint NOT NULL,
    marks numeric(6, 2) CHECK (marks >= 0),
    absent boolean NOT NULL DEFAULT false,
    published boolean NOT NULL DEFAULT false,
    entered_by bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (exam_id, student_id),
    CHECK (absent = (marks IS NULL)),
    FOREIGN KEY (exam_id, course_id) REFERENCES app.exams (id, course_id),
    -- Marks can only be given to a student of the course, who then cannot be removed
    FOREIGN KEY (institution_id, course_id, student_id)
        REFERENCES app.enrolments (institution_id, course_id, student_id),
    FOREIGN KEY (institution_id, entered_by) REFERENCES app.users (institution_id, id)
);
CREATE INDEX ON app.exam_marks (student_id);
CREATE INDEX ON app.exam_marks (course_id);

CREATE TABLE app.assignments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    course_id bigint NOT NULL,
    created_by bigint NOT NULL,
    title text NOT NULL CHECK (title <> ''),
    instructions text NOT NULL DEFAULT '',
    due_at timestamptz NOT NULL,
    max_marks numeric(6, 2) CHECK (max_marks > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, course_id),
    FOREIGN KEY (institution_id, course_id) REFERENCES app.courses (institution_id, id),
    FOREIGN KEY (institution_id, created_by) REFERENCES app.users (institution_id, id)
);
CREATE INDEX ON app.assignments (course_id, due_at);

CREATE TABLE app.assignment_submissions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    assignment_id bigint NOT NULL,
    course_id bigint NOT NULL,
    student_id bigint NOT NULL,
    submitted_at timestamptz,
    marks numeric(6, 2) CHECK (marks >= 0),
    feedback text NOT NULL DEFAULT '',
    published boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (assignment_id, student_id),
    FOREIGN KEY (assignment_id, course_id) REFERENCES app.assignments (id, course_id),
    FOREIGN KEY (institution_id, course_id, student_id)
        REFERENCES app.enrolments (institution_id, course_id, student_id)
);
CREATE INDEX ON app.assignment_submissions (student_id);

CREATE TABLE app.announcements (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    course_id bigint NOT NULL,
    author_id bigint NOT NULL,
    title text NOT NULL CHECK (title <> ''),
    body text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (institution_id, course_id) REFERENCES app.courses (institution_id, id),
    FOREIGN KEY (institution_id, author_id) REFERENCES app.users (institution_id, id)
);
CREATE INDEX ON app.announcements (course_id, created_at);


-- ===== Quizzes: practice (private) and class (official) =====

CREATE TABLE app.quizzes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    institution_id bigint NOT NULL,
    kind text NOT NULL CHECK (kind IN ('practice', 'class')),
    owner_id bigint NOT NULL,       -- the student who practises, or the faculty author
    course_id bigint,
    subject_id bigint,
    topic text NOT NULL CHECK (topic <> ''),
    asked smallint NOT NULL CHECK (asked > 0),
    status text NOT NULL CHECK (status IN ('draft', 'open', 'closed')),
    opens_at timestamptz,
    closes_at timestamptz,
    results_released boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (institution_id, id),
    CHECK ((kind = 'class') = (course_id IS NOT NULL)),
    CHECK (kind = 'practice' OR subject_id IS NULL),
    CHECK (kind = 'class' OR (status = 'open' AND NOT results_released)),
    CHECK (closes_at > opens_at),
    FOREIGN KEY (institution_id, owner_id) REFERENCES app.users (institution_id, id),
    FOREIGN KEY (institution_id, course_id) REFERENCES app.courses (institution_id, id),
    FOREIGN KEY (subject_id, owner_id) REFERENCES app.study_subjects (id, student_id)
        ON DELETE SET NULL (subject_id)
);
CREATE INDEX ON app.quizzes (owner_id, created_at);
CREATE INDEX ON app.quizzes (course_id);
CREATE INDEX ON app.quizzes (subject_id);

CREATE TABLE app.quiz_questions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    quiz_id uuid NOT NULL,
    position smallint NOT NULL CHECK (position > 0),
    question text NOT NULL,
    options jsonb NOT NULL CHECK (jsonb_typeof(options) = 'array'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (quiz_id, position),
    UNIQUE (institution_id, id),
    FOREIGN KEY (institution_id, quiz_id) REFERENCES app.quizzes (institution_id, id)
        ON DELETE CASCADE
);

-- Correct answers are kept apart, so the rules can hide them from a class
CREATE TABLE app.quiz_answer_keys (
    question_id bigint PRIMARY KEY,
    institution_id bigint NOT NULL,
    answer text NOT NULL,
    explanation text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (institution_id, question_id)
        REFERENCES app.quiz_questions (institution_id, id) ON DELETE CASCADE
);

CREATE TABLE app.quiz_attempts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    quiz_id uuid NOT NULL,
    student_id bigint NOT NULL,
    score smallint NOT NULL CHECK (score >= 0),
    total smallint NOT NULL CHECK (total > 0),
    submitted_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (score <= total),
    UNIQUE (quiz_id, student_id),       -- a quiz is scored once
    UNIQUE (id, student_id),
    FOREIGN KEY (institution_id, quiz_id) REFERENCES app.quizzes (institution_id, id),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id)
);
CREATE INDEX ON app.quiz_attempts (student_id, submitted_at);

-- The question is copied here, so an old result stays readable. Attempts moved from the
-- first app have only their wrong answers.
CREATE TABLE app.attempt_answers (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    attempt_id bigint NOT NULL,
    student_id bigint NOT NULL,
    position smallint NOT NULL,
    question text NOT NULL,
    given_answer text,
    correct_answer text NOT NULL,
    is_correct boolean NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (attempt_id, position),
    FOREIGN KEY (institution_id, student_id)
        REFERENCES app.student_profiles (institution_id, user_id),
    FOREIGN KEY (attempt_id, student_id) REFERENCES app.quiz_attempts (id, student_id)
        ON DELETE CASCADE
);
CREATE INDEX ON app.attempt_answers (student_id);


-- ===== System =====

CREATE TABLE app.jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    institution_id bigint NOT NULL,
    user_id bigint NOT NULL,
    kind text NOT NULL,
    params jsonb NOT NULL,
    uses_ai boolean NOT NULL,
    status text NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'running', 'finished', 'failed')),
    tries smallint NOT NULL DEFAULT 0,
    step integer,
    steps integer,
    result jsonb,
    error text,
    finished_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (institution_id, user_id) REFERENCES app.users (institution_id, id)
);
CREATE UNIQUE INDEX one_active_job ON app.jobs (user_id)
    WHERE status IN ('waiting', 'running');
CREATE INDEX ON app.jobs (user_id, created_at);
CREATE INDEX jobs_waiting ON app.jobs (created_at) WHERE status = 'waiting';

CREATE TABLE app.agent_runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    user_id bigint NOT NULL,
    kind text NOT NULL,
    outcome text NOT NULL,
    seconds real NOT NULL,
    calls integer NOT NULL,
    input_tokens integer NOT NULL,
    output_tokens integer NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (institution_id, user_id) REFERENCES app.users (institution_id, id)
);
CREATE INDEX ON app.agent_runs (user_id, created_at);

CREATE TABLE app.notifications (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    user_id bigint NOT NULL,
    kind text NOT NULL,
    title text NOT NULL,
    body text NOT NULL DEFAULT '',
    link text,
    unique_key text NOT NULL,       -- stops the same reminder being sent twice
    read_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, unique_key),
    FOREIGN KEY (institution_id, user_id) REFERENCES app.users (institution_id, id)
);

CREATE TABLE app.device_tokens (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL,
    user_id bigint NOT NULL,
    token text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (institution_id, user_id) REFERENCES app.users (institution_id, id)
);
CREATE INDEX ON app.device_tokens (user_id);

CREATE TABLE app.audit_logs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    institution_id bigint NOT NULL REFERENCES app.institutions,
    actor_id bigint,                -- empty when a setup script made the change
    action text NOT NULL,
    record text NOT NULL,
    record_id bigint NOT NULL,
    old_values jsonb,
    new_values jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON app.audit_logs (institution_id, created_at);


-- ===== Who is asking =====
-- The API only says which user it acts for. Role and institution are looked up here, and
-- a deactivated user counts as nobody.

CREATE FUNCTION app.me() RETURNS bigint
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT id FROM app.users
    WHERE id = nullif(current_setting('app.user_id', true), '')::bigint AND active
$$;

CREATE FUNCTION app.my_institution() RETURNS bigint
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT institution_id FROM app.users WHERE id = app.me()
$$;

CREATE FUNCTION app.my_role() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT role FROM app.users WHERE id = app.me()
$$;

CREATE FUNCTION app.teaches(course bigint) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT app.my_role() = 'faculty' AND EXISTS (
        SELECT 1 FROM app.course_faculty WHERE course_id = course AND faculty_id = app.me())
$$;

CREATE FUNCTION app.studies(course bigint) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT app.my_role() = 'student' AND EXISTS (
        SELECT 1 FROM app.enrolments WHERE course_id = course AND student_id = app.me())
$$;

CREATE FUNCTION app.teaches_student(student bigint) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT app.my_role() = 'faculty' AND EXISTS (
        SELECT 1 FROM app.enrolments e JOIN app.course_faculty f USING (course_id)
        WHERE e.student_id = student AND f.faculty_id = app.me())
$$;

-- What the asker may do with a quiz: 'own', 'teach', 'view', 'take', 'review' or nothing
CREATE FUNCTION app.quiz_access(quiz uuid) RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT CASE
        WHEN q.kind = 'practice' THEN
            CASE WHEN q.owner_id = app.me() AND app.my_role() = 'student' THEN 'own' END
        WHEN app.teaches(q.course_id) THEN 'teach'
        WHEN app.my_role() = 'admin' AND q.institution_id = app.my_institution() THEN 'view'
        WHEN app.studies(q.course_id) AND q.status <> 'draft' THEN
            CASE
                WHEN q.results_released AND EXISTS (
                    SELECT 1 FROM app.quiz_attempts a
                    WHERE a.quiz_id = q.id AND a.student_id = app.me()) THEN 'review'
                WHEN q.status = 'open' AND (q.opens_at IS NULL OR q.opens_at <= now())
                    AND (q.closes_at IS NULL OR q.closes_at > now()) THEN 'take'
            END
    END
    FROM app.quizzes q WHERE q.id = quiz
$$;

-- Sign-in happens before we know who is asking
CREATE FUNCTION app.sign_in(uid text)
RETURNS TABLE (id bigint, institution_id bigint, role text, name text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT u.id, u.institution_id, u.role, u.name FROM app.users u
    WHERE u.firebase_uid = uid AND u.active
$$;

-- The worker may pick up anyone's job, and then acts as that person
CREATE FUNCTION app.take_next_job()
RETURNS TABLE (id uuid, user_id bigint, kind text, params jsonb)
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
    UPDATE app.jobs j SET status = 'running', tries = j.tries + 1
    WHERE j.id = (SELECT w.id FROM app.jobs w JOIN app.users u ON u.id = w.user_id AND u.active
                  WHERE w.status = 'waiting' ORDER BY w.created_at, w.id
                  LIMIT 1 FOR UPDATE OF w SKIP LOCKED)
    RETURNING j.id, j.user_id, j.kind, j.params
$$;


-- ===== Automatic checks and records =====

CREATE FUNCTION app.touch() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END $$;

CREATE FUNCTION app.fixed_columns() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    col text;
BEGIN
    FOREACH col IN ARRAY TG_ARGV LOOP
        IF to_jsonb(NEW) -> col IS DISTINCT FROM to_jsonb(OLD) -> col THEN
            RAISE EXCEPTION '% cannot be changed', col USING ERRCODE = 'check_violation';
        END IF;
    END LOOP;
    RETURN NEW;
END $$;

-- Students may change only how their own profile looks and their study limit
CREATE FUNCTION app.check_student_profile() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    IF app.my_role() = 'student'
            AND (NEW.roll_number, NEW.programme, NEW.year)
                IS DISTINCT FROM (OLD.roll_number, OLD.programme, OLD.year) THEN
        RAISE EXCEPTION 'Only an administrator can change this'
            USING ERRCODE = 'insufficient_privilege';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER check_student_profile BEFORE UPDATE ON app.student_profiles
    FOR EACH ROW EXECUTE FUNCTION app.check_student_profile();

-- A profile must match the user's role, and the role cannot change afterwards
CREATE FUNCTION app.check_profile_role() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM app.users WHERE id = NEW.user_id AND role = TG_ARGV[0]) THEN
        RAISE EXCEPTION 'This user is not a %', TG_ARGV[0] USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER check_role BEFORE INSERT ON app.student_profiles
    FOR EACH ROW EXECUTE FUNCTION app.check_profile_role('student');
CREATE TRIGGER check_role BEFORE INSERT ON app.faculty_profiles
    FOR EACH ROW EXECUTE FUNCTION app.check_profile_role('faculty');

CREATE FUNCTION app.check_user_change() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF NEW.role <> OLD.role AND (
            EXISTS (SELECT 1 FROM app.student_profiles WHERE user_id = OLD.id)
            OR EXISTS (SELECT 1 FROM app.faculty_profiles WHERE user_id = OLD.id)) THEN
        RAISE EXCEPTION 'Create a new account for a different role'
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.role = 'admin' AND OLD.active AND NOT (NEW.role = 'admin' AND NEW.active) THEN
        -- One at a time, so two administrators cannot remove each other at once
        PERFORM 1 FROM app.institutions WHERE id = OLD.institution_id FOR UPDATE;
        IF NOT EXISTS (SELECT 1 FROM app.users WHERE institution_id = OLD.institution_id
                       AND role = 'admin' AND active AND id <> OLD.id) THEN
            RAISE EXCEPTION 'An institution needs at least one active administrator'
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER check_user_change BEFORE UPDATE ON app.users
    FOR EACH ROW EXECUTE FUNCTION app.check_user_change();

CREATE FUNCTION app.check_marks() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    highest numeric;
BEGIN
    IF TG_TABLE_NAME = 'exam_marks' THEN
        SELECT max_marks INTO highest FROM app.exams WHERE id = NEW.exam_id FOR SHARE;
    ELSE
        SELECT max_marks INTO highest FROM app.assignments WHERE id = NEW.assignment_id FOR SHARE;
    END IF;
    IF NEW.marks > highest THEN
        RAISE EXCEPTION 'The highest mark is %', highest USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER check_marks BEFORE INSERT OR UPDATE ON app.exam_marks
    FOR EACH ROW EXECUTE FUNCTION app.check_marks();
CREATE TRIGGER check_marks BEFORE INSERT OR UPDATE ON app.assignment_submissions
    FOR EACH ROW EXECUTE FUNCTION app.check_marks();

CREATE FUNCTION app.check_max_marks() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM app.exam_marks WHERE exam_id = NEW.id AND marks > NEW.max_marks) THEN
        RAISE EXCEPTION 'Some students already have more marks than this'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER check_max_marks BEFORE UPDATE OF max_marks ON app.exams
    FOR EACH ROW EXECUTE FUNCTION app.check_max_marks();

-- Written by the database itself, so the API cannot forget or change it
CREATE FUNCTION app.write_audit() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    old_row jsonb := CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) - 'updated_at' END;
    new_row jsonb := CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) - 'updated_at' END;
BEGIN
    IF old_row IS DISTINCT FROM new_row THEN
        INSERT INTO app.audit_logs (institution_id, actor_id, action, record, record_id,
                                    old_values, new_values)
        VALUES ((coalesce(new_row, old_row) ->> 'institution_id')::bigint,
                app.me(), lower(TG_OP), TG_TABLE_NAME,
                (coalesce(new_row, old_row) ->> 'id')::bigint, old_row, new_row);
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER write_audit AFTER INSERT OR UPDATE OR DELETE ON app.users
    FOR EACH ROW EXECUTE FUNCTION app.write_audit();
CREATE TRIGGER write_audit AFTER INSERT OR UPDATE OR DELETE ON app.exams
    FOR EACH ROW EXECUTE FUNCTION app.write_audit();
CREATE TRIGGER write_audit AFTER INSERT OR UPDATE OR DELETE ON app.exam_marks
    FOR EACH ROW EXECUTE FUNCTION app.write_audit();


-- ===== Row security =====

DO $$
DECLARE
    t text;
    owner_column text;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables
             WHERE schemaname = 'app' AND tablename <> 'alembic_version' LOOP
        EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('CREATE TRIGGER touch BEFORE UPDATE ON app.%I
                        FOR EACH ROW EXECUTE FUNCTION app.touch()', t);
        IF t <> 'institutions' THEN
            EXECUTE format('CREATE TRIGGER keep_institution BEFORE UPDATE ON app.%I
                            FOR EACH ROW EXECUTE FUNCTION app.fixed_columns(''institution_id'')', t);
        END IF;
    END LOOP;

    -- Private study: only the student it belongs to
    FOREACH t IN ARRAY ARRAY['study_subjects', 'documents', 'document_chunks', 'tasks',
            'study_sessions', 'notes', 'note_highlights', 'chat_messages', 'asked_questions'] LOOP
        EXECUTE format('CREATE POLICY own ON app.%I FOR ALL TO app_backend
            USING (student_id = (SELECT app.me()) AND institution_id = (SELECT app.my_institution()))
            WITH CHECK (student_id = (SELECT app.me())
                        AND institution_id = (SELECT app.my_institution()))', t);
    END LOOP;

    -- Personal records of any user
    FOREACH t IN ARRAY ARRAY['jobs', 'agent_runs', 'notifications', 'device_tokens'] LOOP
        EXECUTE format('CREATE POLICY own ON app.%I FOR ALL TO app_backend
            USING (user_id = (SELECT app.me()) AND institution_id = (SELECT app.my_institution()))
            WITH CHECK (user_id = (SELECT app.me())
                        AND institution_id = (SELECT app.my_institution()))', t);
    END LOOP;

    -- Managed by administrators, inside their institution
    FOREACH t IN ARRAY ARRAY['users', 'student_profiles', 'faculty_profiles', 'courses',
            'course_faculty', 'enrolments'] LOOP
        EXECUTE format('CREATE POLICY admin ON app.%I FOR ALL TO app_backend
            USING ((SELECT app.my_role()) = ''admin''
                   AND institution_id = (SELECT app.my_institution()))
            WITH CHECK ((SELECT app.my_role()) = ''admin''
                        AND institution_id = (SELECT app.my_institution()))', t);
    END LOOP;

    -- Official records: taught courses are managed by faculty; administrators may look
    FOREACH t IN ARRAY ARRAY['exams', 'exam_marks', 'assignments', 'assignment_submissions',
            'announcements'] LOOP
        EXECUTE format('CREATE POLICY faculty ON app.%I FOR ALL TO app_backend
            USING (institution_id = (SELECT app.my_institution()) AND app.teaches(course_id))
            WITH CHECK (institution_id = (SELECT app.my_institution())
                        AND app.teaches(course_id))', t);
        EXECUTE format('CREATE POLICY admin_view ON app.%I FOR SELECT TO app_backend
            USING ((SELECT app.my_role()) = ''admin''
                   AND institution_id = (SELECT app.my_institution()))', t);
    END LOOP;
END $$;

CREATE POLICY own ON app.institutions FOR SELECT TO app_backend
    USING (id = (SELECT app.my_institution()));

CREATE POLICY self ON app.users FOR SELECT TO app_backend USING (id = (SELECT app.me()));
CREATE POLICY my_students ON app.users FOR SELECT TO app_backend
    USING (role = 'student' AND institution_id = (SELECT app.my_institution())
           AND app.teaches_student(id));

CREATE POLICY self ON app.student_profiles FOR SELECT TO app_backend
    USING (user_id = (SELECT app.me()));
CREATE POLICY self_change ON app.student_profiles FOR UPDATE TO app_backend
    USING (user_id = (SELECT app.me())) WITH CHECK (user_id = (SELECT app.me()));
CREATE POLICY my_students ON app.student_profiles FOR SELECT TO app_backend
    USING (institution_id = (SELECT app.my_institution()) AND app.teaches_student(user_id));
CREATE POLICY self ON app.faculty_profiles FOR SELECT TO app_backend
    USING (user_id = (SELECT app.me()));

CREATE POLICY members ON app.courses FOR SELECT TO app_backend
    USING (app.teaches(id) OR app.studies(id));
CREATE POLICY self ON app.course_faculty FOR SELECT TO app_backend
    USING (faculty_id = (SELECT app.me()));
CREATE POLICY members ON app.enrolments FOR SELECT TO app_backend
    USING (student_id = (SELECT app.me()) OR app.teaches(course_id));

CREATE POLICY students ON app.exams FOR SELECT TO app_backend USING (app.studies(course_id));
CREATE POLICY students ON app.assignments FOR SELECT TO app_backend USING (app.studies(course_id));
CREATE POLICY students ON app.announcements FOR SELECT TO app_backend USING (app.studies(course_id));
CREATE POLICY own_published ON app.exam_marks FOR SELECT TO app_backend
    USING (student_id = (SELECT app.me()) AND published);
CREATE POLICY own_published ON app.assignment_submissions FOR SELECT TO app_backend
    USING (student_id = (SELECT app.me()) AND published);

-- Practice quizzes belong to one student. Class quizzes belong to the course.
CREATE POLICY practice ON app.quizzes FOR ALL TO app_backend
    USING (kind = 'practice' AND owner_id = (SELECT app.me())
           AND institution_id = (SELECT app.my_institution()))
    WITH CHECK (kind = 'practice' AND owner_id = (SELECT app.me())
                AND (SELECT app.my_role()) = 'student'
                AND institution_id = (SELECT app.my_institution()));
CREATE POLICY class_faculty ON app.quizzes FOR ALL TO app_backend
    USING (kind = 'class' AND app.teaches(course_id)
           AND institution_id = (SELECT app.my_institution()))
    WITH CHECK (kind = 'class' AND app.teaches(course_id)
                AND institution_id = (SELECT app.my_institution()));
CREATE POLICY class_admin ON app.quizzes FOR SELECT TO app_backend
    USING (kind = 'class' AND (SELECT app.my_role()) = 'admin'
           AND institution_id = (SELECT app.my_institution()));
CREATE POLICY class_students ON app.quizzes FOR SELECT TO app_backend
    USING (kind = 'class' AND status <> 'draft' AND app.studies(course_id));

CREATE POLICY readers ON app.quiz_questions FOR SELECT TO app_backend
    USING (app.quiz_access(quiz_id) IS NOT NULL);
CREATE POLICY authors ON app.quiz_questions FOR ALL TO app_backend
    USING (app.quiz_access(quiz_id) IN ('own', 'teach'))
    WITH CHECK (institution_id = (SELECT app.my_institution())
                AND app.quiz_access(quiz_id) IN ('own', 'teach'));

-- A class sees the answers only after handing in and once results are released.
-- The API hides practice answers until the quiz is submitted.
CREATE POLICY readers ON app.quiz_answer_keys FOR SELECT TO app_backend
    USING (EXISTS (SELECT 1 FROM app.quiz_questions q WHERE q.id = question_id
                   AND app.quiz_access(q.quiz_id) IN ('own', 'teach', 'view', 'review')));
CREATE POLICY authors ON app.quiz_answer_keys FOR ALL TO app_backend
    USING (EXISTS (SELECT 1 FROM app.quiz_questions q WHERE q.id = question_id
                   AND app.quiz_access(q.quiz_id) IN ('own', 'teach')))
    WITH CHECK (institution_id = (SELECT app.my_institution())
                AND EXISTS (SELECT 1 FROM app.quiz_questions q WHERE q.id = question_id
                            AND app.quiz_access(q.quiz_id) IN ('own', 'teach')));

-- Students record practice results. Class results will be scored by the database in step
-- 7d, so nobody can write their own class mark.
CREATE POLICY practice ON app.quiz_attempts FOR ALL TO app_backend
    USING (student_id = (SELECT app.me()) AND app.quiz_access(quiz_id) = 'own')
    WITH CHECK (student_id = (SELECT app.me()) AND app.quiz_access(quiz_id) = 'own'
                AND institution_id = (SELECT app.my_institution()));
CREATE POLICY class_results ON app.quiz_attempts FOR SELECT TO app_backend
    USING (app.quiz_access(quiz_id) IN ('teach', 'view')
           OR (student_id = (SELECT app.me()) AND app.quiz_access(quiz_id) = 'review'));
CREATE POLICY practice ON app.attempt_answers FOR ALL TO app_backend
    USING (student_id = (SELECT app.me()) AND EXISTS (
        SELECT 1 FROM app.quiz_attempts a WHERE a.id = attempt_id
        AND app.quiz_access(a.quiz_id) = 'own'))
    WITH CHECK (student_id = (SELECT app.me())
                AND institution_id = (SELECT app.my_institution()) AND EXISTS (
        SELECT 1 FROM app.quiz_attempts a WHERE a.id = attempt_id
        AND app.quiz_access(a.quiz_id) = 'own'));
CREATE POLICY class_results ON app.attempt_answers FOR SELECT TO app_backend
    USING (EXISTS (SELECT 1 FROM app.quiz_attempts a WHERE a.id = attempt_id
                   AND app.quiz_access(a.quiz_id) IN ('teach', 'view', 'review')));

CREATE POLICY admin_view ON app.audit_logs FOR SELECT TO app_backend
    USING ((SELECT app.my_role()) = 'admin' AND institution_id = (SELECT app.my_institution()));


-- ===== What the API's login may do at all =====

REVOKE ALL ON SCHEMA app FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA app FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA app FROM PUBLIC;
DO $$
DECLARE
    r text;
BEGIN
    FOR r IN SELECT rolname FROM pg_roles
             WHERE rolname IN ('anon', 'authenticated', 'service_role') LOOP
        EXECUTE format('REVOKE ALL ON SCHEMA app FROM %I', r);
        EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA app FROM %I', r);
        EXECUTE format('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA app FROM %I', r);
    END LOOP;
END $$;

GRANT USAGE ON SCHEMA app, extensions TO app_backend;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA app TO app_backend;
REVOKE ALL ON app.alembic_version FROM app_backend;
REVOKE INSERT, UPDATE, DELETE ON app.institutions, app.audit_logs FROM app_backend;
REVOKE DELETE ON app.users, app.student_profiles, app.faculty_profiles FROM app_backend;
GRANT EXECUTE ON FUNCTION app.me(), app.my_institution(), app.my_role(), app.teaches(bigint),
    app.studies(bigint), app.teaches_student(bigint), app.quiz_access(uuid),
    app.sign_in(text), app.take_next_job() TO app_backend;
ALTER ROLE app_backend SET search_path = app, extensions;
