"""After a restart, the worker must find interrupted jobs of every user."""
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.execute("""
        CREATE FUNCTION app.recover_jobs(max_tries integer, keep_days integer)
        RETURNS SETOF uuid
        LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
            UPDATE app.jobs SET status = 'failed', finished_at = now(),
                error = 'This was interrupted. Try again.'
            WHERE status = 'running' AND tries >= max_tries;
            UPDATE app.jobs SET status = 'waiting' WHERE status = 'running';
            DELETE FROM app.jobs WHERE finished_at < now() - make_interval(days => keep_days);
            SELECT id FROM app.jobs WHERE status = 'waiting';
        $$""")
    op.execute("REVOKE ALL ON FUNCTION app.recover_jobs(integer, integer) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.recover_jobs(integer, integer) TO app_backend")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
