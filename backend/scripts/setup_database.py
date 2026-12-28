"""Create or update the tables, and give the API its own restricted login.

Needs DATABASE_URL (the administrator login) in backend/.env. Writes APP_DATABASE_URL to
the same file. Safe to run again: existing data and the existing login are kept."""
import re
import secrets
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import psycopg  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from psycopg import sql  # noqa: E402

from app.database import postgres  # noqa: E402

ENV = BACKEND / ".env"


def app_address(admin_address, password):
    """The same server, but as app_backend. Supabase's pooler needs '.project' after it."""
    match = re.fullmatch(r"(postgres(?:ql)?://)[^:/@]+?(\.[a-z0-9]+)?:[^@]*@(.+)", admin_address)
    if not match:
        sys.exit("DATABASE_URL does not have the expected form")
    start, project, server = match.groups()
    return f"{start}{postgres.APP_ROLE}{project or ''}:{password}@{server}"


def main():
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(config, "head")
    print("Tables are up to date.")

    text = ENV.read_text(encoding="utf-8")
    if re.search(r"^APP_DATABASE_URL=.+", text, flags=re.M):
        print("The API's login already exists.")
        return
    password = secrets.token_hex(24)
    with postgres.connect("DATABASE_URL") as conn:
        # Only a scrambled form of the password is sent
        scrambled = conn.pgconn.encrypt_password(
            password.encode(), postgres.APP_ROLE.encode(), b"scram-sha-256").decode()
        conn.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
            sql.Identifier(postgres.APP_ROLE), sql.Literal(scrambled)))
    address = app_address(postgres.address("DATABASE_URL"), password)
    ENV.write_text(text.rstrip("\n") + f"\nAPP_DATABASE_URL={address}\n", encoding="utf-8")
    print("Created the API's login and saved it as APP_DATABASE_URL in backend/.env.")


if __name__ == "__main__":
    try:
        main()
    except psycopg.Error as error:
        sys.exit(f"The database refused this: {error}")
