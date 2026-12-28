import sqlite3

import pytest

from scripts import copy_data


def rows(folder):
    conn = sqlite3.connect(folder / copy_data.DATABASE)
    try:
        return conn.execute("SELECT name FROM students").fetchall()
    finally:
        conn.close()


def test_copy_never_changes_the_original(tmp_path):
    source, target = tmp_path / "real", tmp_path / "copy"
    (source / "libraries" / "1").mkdir(parents=True)
    (source / "libraries" / "1" / "a.txt").write_text("notes")
    conn = sqlite3.connect(source / copy_data.DATABASE)
    conn.executescript("CREATE TABLE students (name); INSERT INTO students VALUES ('Asha');")
    conn.close()
    before = (source / copy_data.DATABASE).read_bytes()

    copy_data.main(source, target)
    assert rows(target) == [("Asha",)]
    assert (target / "libraries" / "1" / "a.txt").read_text() == "notes"

    conn = sqlite3.connect(target / copy_data.DATABASE)
    conn.execute("DELETE FROM students")
    conn.commit()
    conn.close()
    with pytest.raises(SystemExit, match="already a test copy"):
        copy_data.main(source, target)
    assert rows(target) == []
    copy_data.main(source, target, replace=True)
    assert rows(target) == [("Asha",)]
    assert (source / copy_data.DATABASE).read_bytes() == before
