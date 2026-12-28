"""Connections to PostgreSQL.

There are two logins. The administrator login (DATABASE_URL) is only for migrations and
is never put on the server. The API uses APP_DATABASE_URL, a restricted login that has to
obey the row security rules."""
import os
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from app import config  # noqa: F401  (loads backend/.env)

APP_ROLE = "app_backend"


def address(name):
    value = os.getenv(name, "")
    if not value:
        raise RuntimeError(f"{name} is not set in backend/.env")
    return value


def ssl_mode(url):
    """Always encrypted, except for the test database on this computer."""
    host = psycopg.conninfo.conninfo_to_dict(url).get("host", "")
    return "disable" if host in ("localhost", "127.0.0.1") else "require"


def connect(name="APP_DATABASE_URL", **options):
    # Pooled servers may give each transaction another connection, so nothing is prepared
    return psycopg.connect(address(name), sslmode=ssl_mode(address(name)), connect_timeout=15,
                           prepare_threshold=None, row_factory=dict_row, **options)


def admin_engine():
    """For migrations, on this computer only. The server does not have SQLAlchemy."""
    from sqlalchemy import create_engine
    from sqlalchemy.pool import NullPool

    return create_engine("postgresql+psycopg://", poolclass=NullPool,
                         creator=lambda: psycopg.connect(
                             address("DATABASE_URL"), connect_timeout=15,
                             sslmode=ssl_mode(address("DATABASE_URL")),
                             prepare_threshold=None))


@contextmanager
def acting_as(conn, user_id):
    """One transaction in which the database sees user_id as the person asking.

    The database looks up that person's role and institution itself. The setting ends
    with the transaction, so it can never leak into the next request."""
    with conn.transaction():
        conn.execute("SELECT set_config('app.user_id', %s, true)", (str(user_id),))
        yield conn
