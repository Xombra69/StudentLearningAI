"""A small PostgreSQL on this computer, used only by the tests.

The first run takes about half a minute to prepare it in backend/data/test_postgres. Every
test run then gets its own empty copy, so runs side by side cannot disturb each other."""
import atexit
import hashlib
import os
import re
from pathlib import Path

import fasteners
import pgserver
import psutil
import psycopg
from alembic import command
from alembic.config import Config

BACKEND = Path(__file__).resolve().parents[1]
FOLDER = BACKEND / "data" / "test_postgres"
VERSIONS = BACKEND / "migrations" / "versions"


def _prepare(admin, address, name):
    """Create a database with all migrations, to copy from."""
    admin.execute(f"CREATE DATABASE {name}_new")
    with psycopg.connect(address(f"{name}_new"), autocommit=True) as conn:
        conn.execute("CREATE SCHEMA extensions")
        for role in ("anon", "authenticated", "service_role"):      # as on Supabase
            if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone():
                conn.execute(f"CREATE ROLE {role} NOLOGIN")
    os.environ["DATABASE_URL"] = address(f"{name}_new")
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(config, "head")
    admin.execute("ALTER ROLE app_backend LOGIN")
    admin.execute(f"ALTER DATABASE {name}_new RENAME TO {name}")


def start():
    """Point this process at its own empty test database. Never at a real one."""
    os.environ["DATABASE_URL"] = os.environ["APP_DATABASE_URL"] = ""
    os.environ["SUPABASE_SECRET_KEY"] = ""      # files stay on this computer too
    os.environ["APP_ENV"] = "local"
    FOLDER.parent.mkdir(exist_ok=True)
    server = pgserver.get_server(FOLDER)
    base = re.sub(r"^postgresql://postgres:@", "postgresql://postgres:local@", server.get_uri())

    def address(database, user="postgres"):
        return base.replace("//postgres:", f"//{user}:", 1).rsplit("/", 1)[0] + f"/{database}"

    changes = "".join(p.read_text(encoding="utf-8") for p in sorted(VERSIONS.glob("0*")))
    template = "ready_" + hashlib.sha1(changes.encode()).hexdigest()[:12]
    mine = f"test_{os.getpid()}"
    with (fasteners.InterProcessLock(FOLDER.with_suffix(".lock")),
          psycopg.connect(address("postgres"), autocommit=True) as admin):
        names = {r[0] for r in admin.execute("SELECT datname FROM pg_database")}
        for name in names:
            left_over = name.startswith("test_") and not psutil.pid_exists(int(name[5:]))
            if left_over or name == mine or (name.startswith("ready_") and name != template):
                admin.execute(f"DROP DATABASE {name} WITH (FORCE)")
        if template not in names:
            _prepare(admin, address, template)
        admin.execute(f"CREATE DATABASE {mine} TEMPLATE {template}")

    def remove():
        with psycopg.connect(address("postgres"), autocommit=True) as admin:
            admin.execute(f"DROP DATABASE IF EXISTS {mine} WITH (FORCE)")

    atexit.register(remove)     # runs before the server itself is stopped
    os.environ["DATABASE_URL"] = address(mine)
    os.environ["APP_DATABASE_URL"] = address(mine, "app_backend")
