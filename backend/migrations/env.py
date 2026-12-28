"""Runs database changes with the administrator login. The API never uses this login."""
import sys
from pathlib import Path

from alembic import context

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import postgres  # noqa: E402

if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")

with postgres.admin_engine().connect() as connection:
    connection.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS app")
    connection.commit()
    context.configure(connection=connection, version_table_schema="app",
                      transaction_per_migration=True)
    with context.begin_transaction():
        context.run_migrations()
