"""Remembers when a student read the notice about what faculty can see. Empty means not yet, so
students who already have an account see it once too."""
from alembic import op

revision = "0016"
down_revision = "0015"


def upgrade():
    op.execute("ALTER TABLE app.student_profiles ADD notice_seen_at timestamptz")


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
