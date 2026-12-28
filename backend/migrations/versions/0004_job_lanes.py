"""Reading files can take many minutes. It gets its own worker, so that other jobs do not wait."""
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    # take_next_job() stays, because the API that is running now still uses it
    op.execute("""
        CREATE FUNCTION app.take_job(files boolean)
        RETURNS TABLE (id uuid, user_id bigint, kind text, params jsonb)
        LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
            UPDATE app.jobs j SET status = 'running', tries = j.tries + 1
            WHERE j.id = (SELECT w.id FROM app.jobs w
                          JOIN app.users u ON u.id = w.user_id AND u.active
                          WHERE w.status = 'waiting'
                              AND (take_job.files IS NULL OR (w.kind = 'files') = take_job.files)
                          ORDER BY w.created_at, w.id
                          LIMIT 1 FOR UPDATE OF w SKIP LOCKED)
            RETURNING j.id, j.user_id, j.kind, j.params
        $$""")
    op.execute("REVOKE ALL ON FUNCTION app.take_job(boolean) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.take_job(boolean) TO app_backend")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
