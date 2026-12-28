"""First tables and row security rules. The SQL is in 0001_first_tables.sql."""
from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None


def upgrade():
    sql = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    op.get_bind().connection.driver_connection.execute(sql)


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
