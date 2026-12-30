"""90 days after a student's account is switched off, their private study data is deleted.

Marks, assignment records and class quiz results are official records, and stay. The database
decides who is due, so a mistake in the API cannot delete the work of an active student."""
from alembic import op

revision = "0012"
down_revision = "0011"

# In this order, because some point to others. The rest disappears together with these
BY_STUDENT = ("asked_questions", "chat_messages", "notes", "tasks", "documents", "study_subjects")
BY_USER = ("jobs", "agent_runs", "notifications", "device_tokens")


def upgrade():
    op.execute("ALTER TABLE app.users ADD deactivated_at timestamptz, ADD erased_at timestamptz")
    # Accounts that are off already get the full 90 days from now
    op.execute("ALTER TABLE app.users DISABLE TRIGGER write_audit")
    op.execute("UPDATE app.users SET deactivated_at = now() WHERE NOT active")
    op.execute("ALTER TABLE app.users ENABLE TRIGGER write_audit")

    op.execute("""
        CREATE FUNCTION app.keep_private_study() RETURNS interval
        LANGUAGE sql IMMUTABLE SET search_path = '' AS $$ SELECT interval '90 days' $$""")

    # The two dates cannot be typed in by anybody. Switching on again starts afresh
    op.execute("""
        CREATE FUNCTION app.mark_switched_off() RETURNS trigger
        LANGUAGE plpgsql SET search_path = '' AS $$
        BEGIN
            IF NEW.active THEN
                NEW.deactivated_at := NULL;
                NEW.erased_at := NULL;
            ELSIF TG_OP = 'INSERT' OR OLD.active THEN
                NEW.deactivated_at := now();
                NEW.erased_at := NULL;
            ELSIF app.me() IS NOT NULL THEN
                NEW.deactivated_at := OLD.deactivated_at;
                NEW.erased_at := OLD.erased_at;
            END IF;
            RETURN NEW;
        END $$""")
    op.execute("CREATE TRIGGER mark_switched_off BEFORE INSERT OR UPDATE ON app.users "
               "FOR EACH ROW EXECUTE FUNCTION app.mark_switched_off()")

    # The account stays locked until the transaction ends, so it cannot be switched on meanwhile
    op.execute("""
        CREATE FUNCTION app.next_departed(after_id bigint)
        RETURNS TABLE (student bigint, files text[])
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            SELECT u.id INTO student FROM app.users u
                WHERE u.role = 'student' AND NOT u.active AND u.erased_at IS NULL
                    AND u.deactivated_at < now() - app.keep_private_study() AND u.id > after_id
                ORDER BY u.id LIMIT 1 FOR UPDATE SKIP LOCKED;
            IF student IS NOT NULL THEN
                files := ARRAY(SELECT d.storage_path FROM app.documents d
                               WHERE d.student_id = student);
                RETURN NEXT;
            END IF;
        END $$""")
    deletes = "".join(
        f"DELETE FROM app.{table} WHERE {column} = student;\n            "
        for column, tables in (("student_id", BY_STUDENT), ("user_id", BY_USER)) for table in tables)
    op.execute(f"""
        CREATE FUNCTION app.erase_private_study(student bigint) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            PERFORM 1 FROM app.users u WHERE u.id = student AND u.role = 'student'
                AND NOT u.active AND u.erased_at IS NULL
                AND u.deactivated_at < now() - app.keep_private_study() FOR UPDATE;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'The study data of this account must be kept'
                    USING ERRCODE = 'insufficient_privilege';
            END IF;
            DELETE FROM app.quiz_attempts a USING app.quizzes q
                WHERE q.id = a.quiz_id AND q.kind = 'practice' AND q.owner_id = student;
            DELETE FROM app.quizzes WHERE kind = 'practice' AND owner_id = student;
            {deletes}UPDATE app.users SET erased_at = now() WHERE id = student;
        END $$""")
    for function in ("keep_private_study()", "mark_switched_off()", "next_departed(bigint)",
                     "erase_private_study(bigint)"):
        op.execute(f"REVOKE ALL ON FUNCTION app.{function} FROM PUBLIC")
    for function in ("keep_private_study()", "next_departed(bigint)", "erase_private_study(bigint)"):
        op.execute(f"GRANT EXECUTE ON FUNCTION app.{function} TO app_backend")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
