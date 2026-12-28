"""Assignment marks get the same protection as exam marks: every change is recorded, and the
maximum cannot drop below marks that were already given."""
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade():
    op.execute("CREATE TRIGGER write_audit AFTER INSERT OR UPDATE OR DELETE "
               "ON app.assignment_submissions FOR EACH ROW EXECUTE FUNCTION app.write_audit()")
    op.execute("""
        CREATE FUNCTION app.check_assignment_max() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM app.assignment_submissions WHERE assignment_id = NEW.id
                       AND (NEW.max_marks IS NULL AND marks IS NOT NULL
                            OR marks > NEW.max_marks)) THEN
                RAISE EXCEPTION 'Some students already have more marks than this'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$""")
    op.execute("REVOKE ALL ON FUNCTION app.check_assignment_max() FROM PUBLIC")
    op.execute("CREATE TRIGGER check_max_marks BEFORE UPDATE OF max_marks ON app.assignments "
               "FOR EACH ROW EXECUTE FUNCTION app.check_assignment_max()")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
