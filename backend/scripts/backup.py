"""Save the whole database and all uploaded files to this computer, and put them back.

    .venv\\Scripts\\python scripts\\backup.py save
    .venv\\Scripts\\python scripts\\backup.py practise data\\backups\\NAME.zip
    .venv\\Scripts\\python scripts\\backup.py restore data\\backups\\NAME.zip

"practise" restores into a temporary database on this computer, and touches nothing else.
"restore" uses DATABASE_URL. It only fills an empty database, prepared with "alembic upgrade
head", so it can never overwrite records.

A backup holds everybody's personal records. Keep it private, and delete old ones. It does not
hold passwords (Firebase keeps those) or the settings in .env."""
import hashlib
import json
import os
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from psycopg import sql  # noqa: E402

from app import storage  # noqa: E402
from app.database import postgres  # noqa: E402

FOLDER = Path(__file__).resolve().parents[1] / "data" / "backups"


class BackupError(Exception):
    pass


def _tables(conn):
    """Every table with the columns that can be written."""
    rows = conn.execute("""
        SELECT c.relname AS name, array_agg(a.attname::text ORDER BY a.attnum) AS columns
        FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid
        WHERE c.relnamespace = 'app'::regnamespace AND c.relkind = 'r'
            AND a.attnum > 0 AND NOT a.attisdropped AND a.attgenerated = ''
            AND c.relname <> 'alembic_version'
        GROUP BY c.relname ORDER BY c.relname""").fetchall()
    return {r["name"]: r["columns"] for r in rows}


def _read(conn, table, columns):
    """A table as text, always in the same order, so that two copies can be compared."""
    names = sql.SQL(", ").join(map(sql.Identifier, columns))
    query = sql.SQL('COPY (SELECT {} FROM app.{} t ORDER BY t::text COLLATE "C") TO STDOUT').format(
        names, sql.Identifier(table))
    with conn.cursor().copy(query) as copy:
        return b"".join(copy)


def _version(conn):
    return conn.execute("SELECT version_num FROM app.alembic_version").fetchone()["version_num"]


def _sum(data):
    return hashlib.sha256(data).hexdigest()


def _same_text(conn):
    """Dates and numbers are written the same way on every server."""
    conn.execute("SET LOCAL TIME ZONE 0; SET LOCAL DateStyle = 'ISO'; "
                 "SET LOCAL extra_float_digits = 1; SET LOCAL search_path = app, extensions")


def save(folder=FOLDER):
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{datetime.now(timezone.utc):%Y-%m-%d-%H%M%S}.zip"
    unfinished = target.with_suffix(".part")
    try:
        with (postgres.connect("DATABASE_URL", autocommit=True) as conn,
              zipfile.ZipFile(unfinished, "w", zipfile.ZIP_DEFLATED) as out, conn.transaction()):
            # All tables as they were at one moment, while people keep working
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            _same_text(conn)
            tables = _tables(conn)
            about = {"made_at": datetime.now(timezone.utc).isoformat(), "version": _version(conn),
                     "tables": {}, "files": {}}
            for table, columns in tables.items():
                data = _read(conn, table, columns)
                out.writestr(f"tables/{table}", data)
                about["tables"][table] = {"columns": columns, "rows": data.count(b"\n"),
                                          "sum": _sum(data)}
            about["counters"] = {r["sequencename"]: r["last_value"] for r in conn.execute(
                "SELECT sequencename, last_value FROM pg_sequences WHERE schemaname = 'app' "
                "AND last_value IS NOT NULL")}
            # Looks at the tables that are there: a backup is made before the database is updated
            paths = [row["storage_path"] for table, columns in tables.items()
                     if "storage_path" in columns
                     for row in conn.execute(sql.SQL(
                         "SELECT storage_path FROM app.{} WHERE storage_path IS NOT NULL").format(
                             sql.Identifier(table)))]
            for path in sorted(paths):
                data = storage.read(path)
                out.writestr(f"files/{path}", data)
                about["files"][path] = _sum(data)
            out.writestr("about.json", json.dumps(about, indent=1))
        unfinished.rename(target)
    finally:
        unfinished.unlink(missing_ok=True)
    return target, about


def restore(source):
    """Fill an empty database. Everything is checked first, and it is all or nothing."""
    with zipfile.ZipFile(source) as saved:
        about = json.loads(saved.read("about.json"))
        for kind in ("tables", "files"):
            for name, expected in about[kind].items():
                expected = expected["sum"] if kind == "tables" else expected
                if _sum(saved.read(f"{kind}/{name}")) != expected:
                    raise BackupError(f"The backup is damaged: {name}")
        with postgres.connect("DATABASE_URL", autocommit=True) as conn, conn.transaction():
            _same_text(conn)
            if _version(conn) != about["version"]:
                raise BackupError(f"Prepare the database with: alembic upgrade {about['version']}")
            tables = _tables(conn)
            if tables != {name: t["columns"] for name, t in about["tables"].items()}:
                raise BackupError("The tables are not the same as in the backup.")
            for table in tables:
                if conn.execute(sql.SQL("SELECT 1 FROM app.{} LIMIT 1").format(
                        sql.Identifier(table))).fetchone():
                    raise BackupError("This database is not empty. Nothing was changed.")
            # Nothing may react to these records: they already happened, and are complete
            conn.execute("SET LOCAL session_replication_role = replica")
            for table, columns in tables.items():
                with conn.cursor().copy(sql.SQL("COPY app.{} ({}) FROM STDIN").format(
                        sql.Identifier(table),
                        sql.SQL(", ").join(map(sql.Identifier, columns)))) as copy:
                    copy.write(saved.read(f"tables/{table}"))
                if _sum(_read(conn, table, columns)) != about["tables"][table]["sum"]:
                    raise BackupError(f"{table} is not the same after restoring. Nothing was changed.")
            for name, value in about["counters"].items():
                conn.execute("SELECT setval(format('app.%%I', %s::text)::regclass, %s)", (name, value))
            for path, expected in about["files"].items():
                storage.save(path, saved.read(f"files/{path}"))
                if _sum(storage.read(path)) != expected:
                    raise BackupError(f"File {path} is not the same after restoring.")
    return about


def practise(source):
    from app import config
    from scripts import local_postgres

    local_postgres.start()
    config.SUPABASE_SECRET_KEY = ""
    assert "@127.0.0.1:" in os.environ["DATABASE_URL"] and not storage.in_supabase()
    with tempfile.TemporaryDirectory() as folder:
        storage.FILES_DIR = Path(folder)
        return restore(source)


def main():
    action, *rest = sys.argv[1:] or [""]
    if action == "save" and not rest:
        target, about = save()
        print("Saved", target)
    elif action in ("practise", "restore") and len(rest) == 1:
        about = {"practise": practise, "restore": restore}[action](Path(rest[0]))
        print("Restored, and every table and file is exactly the same.")
    else:
        sys.exit(__doc__)
    print(f"{sum(t['rows'] for t in about['tables'].values())} records in {len(about['tables'])} "
          f"tables, {len(about['files'])} files, from {about['made_at'][:16]} UTC")


if __name__ == "__main__":
    try:
        main()
    except (BackupError, storage.StorageError) as error:
        sys.exit(str(error))
