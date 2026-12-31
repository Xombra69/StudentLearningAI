"""Course registration, and handing in assignments as files.

The website calls app.programmes "courses" and app.courses "subjects": a programme is what an
administrator designs and students register for, and its subjects are the courses that faculty
teach. Everybody who is enrolled in a course gets a subject of the same name for their notes.
That is no consent to share practice results: study_subjects.course_id stays the student's."""
from alembic import op

revision = "0017"
down_revision = "0016"

ADMIN = "(SELECT app.my_role()) = 'admin' AND institution_id = (SELECT app.my_institution())"
STAMPS = "created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()"


def upgrade():
    # ---- What students register for ----
    op.execute(f"""
        CREATE TABLE app.programmes (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            institution_id bigint NOT NULL REFERENCES app.institutions,
            name text NOT NULL CHECK (name <> ''),
            open boolean NOT NULL DEFAULT true,     -- whether students can register now
            {STAMPS},
            UNIQUE (institution_id, id)
        )""")
    op.execute("CREATE UNIQUE INDEX ON app.programmes (institution_id, lower(name))")
    op.execute(f"""
        CREATE TABLE app.programme_courses (
            programme_id bigint NOT NULL,
            course_id bigint NOT NULL,
            institution_id bigint NOT NULL,
            {STAMPS},
            PRIMARY KEY (programme_id, course_id),
            FOREIGN KEY (institution_id, programme_id)
                REFERENCES app.programmes (institution_id, id) ON DELETE CASCADE,
            FOREIGN KEY (institution_id, course_id)
                REFERENCES app.courses (institution_id, id) ON DELETE CASCADE
        )""")
    op.execute("CREATE INDEX ON app.programme_courses (course_id)")
    op.execute(f"""
        CREATE TABLE app.registrations (
            programme_id bigint NOT NULL,
            student_id bigint NOT NULL,
            institution_id bigint NOT NULL,
            {STAMPS},
            PRIMARY KEY (programme_id, student_id),
            FOREIGN KEY (institution_id, programme_id) REFERENCES app.programmes (institution_id, id),
            FOREIGN KEY (institution_id, student_id)
                REFERENCES app.student_profiles (institution_id, user_id)
        )""")
    op.execute("CREATE INDEX ON app.registrations (student_id)")

    # ---- The files of a hand-in ----
    op.execute(f"""
        CREATE TABLE app.submission_files (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            institution_id bigint NOT NULL,
            assignment_id bigint NOT NULL,
            course_id bigint NOT NULL,
            student_id bigint NOT NULL,
            position smallint NOT NULL CHECK (position > 0),
            name text NOT NULL CHECK (name <> ''),
            kind text NOT NULL CHECK (kind IN ('jpg', 'png', 'pdf', 'docx')),
            size integer NOT NULL CHECK (size > 0),
            storage_path text NOT NULL UNIQUE,
            {STAMPS},
            UNIQUE (assignment_id, student_id, position),
            -- While there are files, the record that they were handed in cannot be removed
            FOREIGN KEY (assignment_id, student_id)
                REFERENCES app.assignment_submissions (assignment_id, student_id),
            FOREIGN KEY (assignment_id, course_id) REFERENCES app.assignments (id, course_id),
            FOREIGN KEY (institution_id, student_id)
                REFERENCES app.student_profiles (institution_id, user_id)
        )""")
    op.execute("CREATE INDEX ON app.submission_files (student_id)")

    for table in ("programmes", "programme_courses", "registrations", "submission_files"):
        op.execute(f"CREATE TRIGGER touch BEFORE UPDATE ON app.{table} "
                   "FOR EACH ROW EXECUTE FUNCTION app.touch()")
        op.execute(f"CREATE TRIGGER keep_institution BEFORE UPDATE ON app.{table} "
                   "FOR EACH ROW EXECUTE FUNCTION app.fixed_columns('institution_id')")
        op.execute(f"ALTER TABLE app.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON app.{table} FROM PUBLIC")
        if table == "submission_files":
            continue
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON app.{table} TO app_backend")
        op.execute(f"CREATE POLICY admin ON app.{table} FOR ALL TO app_backend "
                   f"USING ({ADMIN}) WITH CHECK ({ADMIN})")
    # Files are written only by app.hand_in below
    op.execute("GRANT SELECT ON app.submission_files TO app_backend")
    op.execute("CREATE POLICY own ON app.submission_files FOR SELECT TO app_backend "
               "USING (student_id = (SELECT app.me()))")
    op.execute("CREATE POLICY faculty ON app.submission_files FOR SELECT TO app_backend "
               "USING (institution_id = (SELECT app.my_institution()) AND app.teaches(course_id))")

    # ---- A subject for every course a student is enrolled in ----
    op.execute("""
        ALTER TABLE app.study_subjects ADD enrolled_course_id bigint,
            ADD FOREIGN KEY (enrolled_course_id, student_id)
                REFERENCES app.enrolments (course_id, student_id)
                ON DELETE SET NULL (enrolled_course_id)""")
    op.execute("CREATE UNIQUE INDEX ON app.study_subjects (enrolled_course_id, student_id)")
    op.execute("""
        CREATE FUNCTION app.give_subject(course bigint, student bigint) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            c app.courses;
        BEGIN
            IF EXISTS (SELECT 1 FROM app.study_subjects s
                       WHERE s.enrolled_course_id = course AND s.student_id = student) THEN
                RETURN;
            END IF;
            SELECT * INTO c FROM app.courses WHERE id = course;
            -- One the student already made by this name keeps its files
            UPDATE app.study_subjects s SET enrolled_course_id = course
                WHERE s.student_id = student AND lower(s.name) = lower(c.name)
                    AND s.enrolled_course_id IS NULL;
            IF FOUND THEN
                RETURN;
            END IF;
            -- The same subject in an earlier term already has the plain name
            INSERT INTO app.study_subjects (institution_id, student_id, name, enrolled_course_id)
                SELECT c.institution_id, student, n.name, course
                FROM unnest(ARRAY[c.name, c.name || ' (' || concat_ws(' ', c.code, nullif(c.term, '')) || ')',
                                  c.name || ' (' || c.id || ')']) WITH ORDINALITY AS n (name, place)
                WHERE NOT EXISTS (SELECT 1 FROM app.study_subjects s
                                  WHERE s.student_id = student AND lower(s.name) = lower(n.name))
                ORDER BY n.place LIMIT 1;
        END $$""")
    op.execute("""
        CREATE FUNCTION app.follow_enrolment() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            IF TG_TABLE_NAME = 'enrolments' THEN
                PERFORM app.give_subject(NEW.course_id, NEW.student_id);
            ELSIF TG_TABLE_NAME = 'users' THEN      -- switched on again, maybe after the erasure
                PERFORM app.give_subject(e.course_id, e.student_id)
                    FROM app.enrolments e WHERE e.student_id = NEW.id;
            ELSE
                UPDATE app.study_subjects s SET name = NEW.name
                    WHERE s.enrolled_course_id = NEW.id AND s.name = OLD.name
                        AND NOT EXISTS (SELECT 1 FROM app.study_subjects o
                                        WHERE o.student_id = s.student_id AND o.id <> s.id
                                            AND lower(o.name) = lower(NEW.name));
            END IF;
            RETURN NULL;
        END $$""")
    op.execute("CREATE TRIGGER give_subject AFTER INSERT ON app.enrolments "
               "FOR EACH ROW EXECUTE FUNCTION app.follow_enrolment()")
    op.execute("CREATE TRIGGER give_subjects AFTER UPDATE OF active ON app.users FOR EACH ROW "
               "WHEN (NEW.active AND NOT OLD.active) EXECUTE FUNCTION app.follow_enrolment()")
    op.execute("CREATE TRIGGER rename_subjects AFTER UPDATE OF name ON app.courses FOR EACH ROW "
               "WHEN (NEW.name <> OLD.name) EXECUTE FUNCTION app.follow_enrolment()")
    op.execute("SELECT app.give_subject(e.course_id, e.student_id) FROM app.enrolments e "
               "JOIN app.users u ON u.id = e.student_id AND u.active")

    # ---- Registering ----
    # Students cannot read courses they are not in, so these show exactly what is on offer
    op.execute("""
        CREATE FUNCTION app.offered_programmes()
        RETURNS TABLE (id bigint, name text, open boolean, registered boolean, course_id bigint,
                       code text, course_name text, term text, enrolled boolean)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
            SELECT p.id, p.name, p.open, r.student_id IS NOT NULL, c.id, c.code, c.name, c.term,
                   e.student_id IS NOT NULL
            FROM app.programmes p
            LEFT JOIN app.registrations r ON r.programme_id = p.id AND r.student_id = app.me()
            JOIN app.programme_courses x ON x.programme_id = p.id
            JOIN app.courses c ON c.id = x.course_id
            LEFT JOIN app.enrolments e ON e.course_id = c.id AND e.student_id = app.me()
            WHERE app.my_role() = 'student' AND p.institution_id = app.my_institution()
                AND (p.open OR r.student_id IS NOT NULL)
            ORDER BY r.student_id IS NULL, lower(p.name), lower(c.name), c.id
        $$""")
    op.execute("""
        CREATE FUNCTION app.register(programme bigint, courses bigint[]) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            PERFORM 1 FROM app.programmes p WHERE p.id = programme AND p.open
                AND p.institution_id = app.my_institution() FOR SHARE;
            IF NOT FOUND OR app.my_role() IS DISTINCT FROM 'student' THEN
                RAISE EXCEPTION 'Not open for registration' USING ERRCODE = 'insufficient_privilege';
            END IF;
            IF coalesce(cardinality(courses), 0) = 0 OR EXISTS (
                    SELECT 1 FROM unnest(courses) AS c (id) WHERE NOT EXISTS (
                        SELECT 1 FROM app.programme_courses x
                        WHERE x.programme_id = programme AND x.course_id = c.id)) THEN
                RAISE EXCEPTION 'Not a subject of this course' USING ERRCODE = 'check_violation';
            END IF;
            INSERT INTO app.registrations (programme_id, student_id, institution_id)
                VALUES (programme, app.me(), app.my_institution()) ON CONFLICT DO NOTHING;
            INSERT INTO app.enrolments (course_id, student_id, institution_id)
                SELECT DISTINCT c.id, app.me(), app.my_institution() FROM unnest(courses) AS c (id)
                ON CONFLICT DO NOTHING;
        END $$""")

    # ---- Handing in ----
    # Replaces earlier files and returns where those were kept, so that they can be deleted
    op.execute("""
        CREATE FUNCTION app.hand_in(assignment bigint, files jsonb) RETURNS SETOF text
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            a app.assignments;
            marked boolean;
        BEGIN
            SELECT * INTO a FROM app.assignments WHERE id = assignment FOR SHARE;
            IF NOT FOUND OR NOT app.studies(a.course_id) OR a.due_at <= now() THEN
                RAISE EXCEPTION 'Not open for hand-ins' USING ERRCODE = 'insufficient_privilege';
            END IF;
            IF coalesce(jsonb_array_length(files), 0) = 0 THEN
                RAISE EXCEPTION 'No files' USING ERRCODE = 'check_violation';
            END IF;
            INSERT INTO app.assignment_submissions AS s
                    (institution_id, assignment_id, course_id, student_id, submitted_at)
                VALUES (a.institution_id, a.id, a.course_id, app.me(), now())
                ON CONFLICT (assignment_id, student_id) DO UPDATE SET submitted_at = now()
                RETURNING s.marks IS NOT NULL INTO marked;
            IF marked THEN
                RAISE EXCEPTION 'Already marked' USING ERRCODE = 'object_in_use';
            END IF;
            RETURN QUERY DELETE FROM app.submission_files f
                WHERE f.assignment_id = a.id AND f.student_id = app.me() RETURNING f.storage_path;
            INSERT INTO app.submission_files (institution_id, assignment_id, course_id, student_id,
                                              position, name, kind, size, storage_path)
                SELECT a.institution_id, a.id, a.course_id, app.me(), f.place, f.item ->> 'name',
                       f.item ->> 'kind', (f.item ->> 'size')::integer, f.item ->> 'path'
                FROM jsonb_array_elements(files) WITH ORDINALITY AS f (item, place);
        END $$""")

    # ---- Assignments have their own page now ----
    for function, old, new in (
            ("notify_assignment()", "'/marks', 'assignment:'",
             "'/my-assignments?id=' || NEW.id, 'assignment:'"),
            ("make_reminders(timestamptz)", "'/marks', 'assignment-due:'",
             "'/my-assignments?id=' || a.id, 'assignment-due:'"),
            ("notify_result()", "'/marks', key",
             "CASE WHEN TG_TABLE_NAME = 'exam_marks' THEN '/marks' "
             "ELSE '/my-assignments?id=' || (row ->> 'assignment_id') END, key")):
        op.execute(f"""
            DO $do$ DECLARE body text := pg_get_functiondef('app.{function}'::regprocedure);
            BEGIN
                IF strpos(body, $x${old}$x$) = 0 THEN RAISE EXCEPTION 'Nothing to replace'; END IF;
                EXECUTE replace(body, $x${old}$x$, $x${new}$x$);
            END $do$""")
    op.execute("""
        UPDATE app.notifications SET link = '/my-assignments?id=' || split_part(unique_key, ':', 2)
        WHERE unique_key ~ '^assignment(-due|-result)?:'""")

    for function in ("give_subject(bigint, bigint)", "follow_enrolment()", "offered_programmes()",
                     "register(bigint, bigint[])", "hand_in(bigint, jsonb)"):
        op.execute(f"REVOKE ALL ON FUNCTION app.{function} FROM PUBLIC")
    for function in ("offered_programmes()", "register(bigint, bigint[])", "hand_in(bigint, jsonb)"):
        op.execute(f"GRANT EXECUTE ON FUNCTION app.{function} TO app_backend")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
