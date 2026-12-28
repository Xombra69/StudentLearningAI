"""Nobody can enter marks, assignments, announcements or quizzes in another person's name."""
from alembic import op

revision = "0002"
down_revision = "0001"

SIGNED = {"exam_marks": "entered_by", "assignments": "created_by",
          "announcements": "author_id", "quizzes": "owner_id"}


def upgrade():
    op.execute("""
        CREATE FUNCTION app.check_signature() RETURNS trigger
        LANGUAGE plpgsql SET search_path = '' AS $$
        DECLARE
            signed text := to_jsonb(NEW) ->> TG_ARGV[0];
        BEGIN
            -- Setup scripts act for nobody, and a colleague's edit keeps the first name
            IF app.me() IS NULL
                    OR (TG_OP = 'UPDATE' AND signed = to_jsonb(OLD) ->> TG_ARGV[0]) THEN
                RETURN NEW;
            END IF;
            IF signed IS DISTINCT FROM app.me()::text THEN
                RAISE EXCEPTION 'This must be entered in your own name'
                    USING ERRCODE = 'insufficient_privilege';
            END IF;
            RETURN NEW;
        END $$""")
    op.execute("REVOKE ALL ON FUNCTION app.check_signature() FROM PUBLIC")
    for table, column in SIGNED.items():
        op.execute(f"CREATE TRIGGER check_signature BEFORE INSERT OR UPDATE ON app.{table} "
                   f"FOR EACH ROW EXECUTE FUNCTION app.check_signature('{column}')")
    # The administrator login may act as the API's role, which the security tests need
    op.execute("GRANT app_backend TO CURRENT_USER WITH SET TRUE, INHERIT FALSE")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
