"""Saving everything and putting it back."""
import json
import zipfile

import pytest

from app import storage
from scripts import backup
from tests.database import empty, root
from tests.test_courses import course, join  # noqa: F401  (fixtures)
from tests.test_library import shelves  # noqa: F401
from tests.test_sign_in import as_, fake, people  # noqa: F401
from tests.test_teaching import exam, mark  # noqa: F401


@pytest.fixture
def saved(shelves, as_, people, exam, tmp_path):  # noqa: F811
    mark(as_, exam, (people["Student"], 25))
    as_("Teacher", "POST", f"/teaching/exams/{exam}/publish", json={"published": True})
    return backup.save(tmp_path / "backups")


def everything():
    with backup.postgres.connect("DATABASE_URL") as conn:
        backup._same_text(conn)
        return {name: backup._read(conn, name, columns)
                for name, columns in backup._tables(conn).items()}


def test_everything_comes_back(saved, tmp_path, monkeypatch, as_, people):  # noqa: F811
    target, about = saved
    before = everything()
    assert before["document_chunks"] and before["exam_marks"] and before["notifications"]
    assert about["files"] and target.suffix == ".zip"
    empty()
    monkeypatch.setattr(storage, "FILES_DIR", tmp_path / "other")
    backup.restore(target)
    assert everything() == before                       # and no trigger added anything
    assert all(storage.read(path) for path in about["files"])
    assert as_("Student", "GET", "/my-courses").json()[0]["exams"][0]["marks"] == 25
    new = root("INSERT INTO app.institutions (name) VALUES ('N') RETURNING id")[0]["id"]
    assert new > about["counters"]["institutions_id_seq"] - 1


def test_records_are_never_overwritten(saved):
    before = everything()
    with pytest.raises(backup.BackupError, match="not empty"):
        backup.restore(saved[0])
    assert everything() == before


def changed(source, target, name, change):
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w") as new:
        for item in old.namelist():
            data = old.read(item)
            new.writestr(item, change(data) if item == name else data)
    return target


def test_a_damaged_or_foreign_backup_is_refused(saved, tmp_path):
    empty()
    damaged = changed(saved[0], tmp_path / "1.zip", "tables/users",
                      lambda data: data.replace(b"Student", b"Stranger"))
    with pytest.raises(backup.BackupError, match="damaged"):
        backup.restore(damaged)
    other = changed(saved[0], tmp_path / "2.zip", "about.json",
                    lambda data: json.dumps({**json.loads(data), "version": "0001"}).encode())
    with pytest.raises(backup.BackupError, match="alembic upgrade 0001"):
        backup.restore(other)
    assert not any(everything().values())


def test_a_database_that_is_not_updated_yet_can_be_saved(saved, tmp_path, monkeypatch):
    """The backup before an update is made by the new code, while the new tables are missing."""
    real = backup._tables
    monkeypatch.setattr(backup, "_tables", lambda conn: {
        name: columns for name, columns in real(conn).items() if name != "submission_files"})
    _, about = backup.save(tmp_path / "older")
    assert "submission_files" not in about["tables"] and about["files"] == saved[1]["files"]


def test_handed_in_files_are_saved(as_, people, exam, course, tmp_path):  # noqa: F811
    essay = as_("Teacher", "POST", f"/teaching/courses/{course}/assignments", json={
        "title": "Essay", "due_at": "2099-01-10T18:00"}).json()["assignments"][0]["id"]
    sent = as_("Student", "POST", f"/assignments/{essay}/files",
               files=[("files", ("a.pdf", b"%PDF-1.7 text"))])
    assert sent.status_code == 200, sent.text
    _, about = backup.save(tmp_path / "backups")
    assert len(about["files"]) == 1
