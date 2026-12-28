import pytest

from app.database import db
from app.rag import ingest, library, retriever


def names(student_id, subject_id=None):
    return [f["name"] for f in library.list_files(student_id, subject_id)]


def sources(found):
    return sorted({p["source"] for p in found})


@pytest.fixture
def shelves(sid):
    """Two subjects with one file each, and a second student with one file."""
    class S:
        one, two = sid, db.add_student("Two", "BSc")
        graphs, cooking = db.add_subject(sid, "Graphs"), db.add_subject(sid, "Cooking")
    S.other = db.add_subject(S.two, "Graphs")
    assert library.add_file(S.one, S.graphs, "graphs.txt",
                            b"A graph has nodes and edges. Nodes are joined by edges.") == (
        True, "Added graphs.txt")
    assert library.add_file(S.one, S.cooking, "cooking.txt",
                            b"Boil rice in water. Rice needs water and heat.")[0]
    assert library.add_file(S.two, S.other, "other.txt",
                            b"Social networks link people. People are nodes.")[0]
    return S


def test_students_have_separate_libraries(shelves):
    s = shelves
    assert names(s.one) == ["cooking.txt", "graphs.txt"]
    assert names(s.two) == ["other.txt"]
    assert sources(retriever.search(s.one, "water rice", top_k=10)) == [
        "cooking.txt", "graphs.txt"]
    assert sources(retriever.search(s.two, "water rice", top_k=10)) == ["other.txt"]


def test_search_can_be_limited_to_a_subject(shelves):
    s = shelves
    assert retriever.search(s.one, "water", 1)[0]["source"] == "cooking.txt"
    assert sources(retriever.search(s.one, "water", 5, s.graphs)) == ["graphs.txt"]
    assert retriever.search(s.one, "water", 5, db.add_subject(s.one, "Empty")) == []


@pytest.mark.parametrize("name, data, message", [
    ("graphs.txt", b"again", "graphs.txt is already in this subject"),
    ("empty.txt", b"   ", "Could not add empty.txt: no readable text (is it a scanned PDF?)"),
    ("picture.png", b"x", "picture.png: use a PDF, Word, text or Markdown file"),
])
def test_bad_files_are_refused(shelves, name, data, message):
    assert library.add_file(shelves.one, shelves.graphs, name, data) == (False, message)
    assert names(shelves.one, shelves.graphs) == ["graphs.txt"]


def test_moving_a_file(shelves):
    s = shelves
    assert library.move_file(s.one, s.cooking, s.graphs, "cooking.txt") == (
        True, "Moved cooking.txt")
    assert names(s.one, s.graphs) == ["cooking.txt", "graphs.txt"]
    assert "cooking.txt" in sources(retriever.search(s.one, "rice", 5, s.graphs))


def test_moving_never_overwrites(shelves):
    s = shelves
    library.add_file(s.one, s.graphs, "same.txt", b"A file in Graphs.")
    library.add_file(s.one, s.cooking, "same.txt", b"A file in Cooking.")
    assert library.move_file(s.one, s.graphs, s.cooking, "same.txt") == (
        False, "same.txt is already in that subject")
    for subject, text in ((s.graphs, "A file in Graphs."), (s.cooking, "A file in Cooking.")):
        assert (ingest.subject_dir(s.one, subject) / "same.txt").read_text() == text


def test_removing_files_and_subjects(shelves):
    s = shelves
    library.add_file(s.one, s.graphs, "same.txt", b"A file in Graphs.")
    library.add_file(s.one, s.cooking, "same.txt", b"A file in Cooking.")
    library.remove_file(s.one, s.cooking, "same.txt")
    assert names(s.one, s.cooking) == ["cooking.txt"]
    assert names(s.one, s.graphs) == ["graphs.txt", "same.txt"]
    library.delete_subject(s.one, s.graphs)
    assert [x["name"] for x in db.list_subjects(s.one)] == ["Cooking"]
    assert sources(retriever.search(s.one, "rice", 5)) == ["cooking.txt"]
    assert sources(retriever.search(s.two, "people", 5)) == ["other.txt"]


def test_empty_library_has_no_index(sid):
    solo = db.add_subject(sid, "Solo")
    library.add_file(sid, solo, "only.txt", b"Just one small file.")
    assert retriever.index_path(sid).exists()
    library.remove_file(sid, solo, "only.txt")
    assert retriever.search(sid, "file", 3) == []
    assert not retriever.index_path(sid).exists()


def test_old_shared_library_moves_to_the_first_profile(shelves, monkeypatch):
    s = shelves
    ingest.LEGACY_DIR.mkdir()
    (ingest.LEGACY_DIR / "old.txt").write_text("Old shared notes about rdf triples.")
    ingest.LEGACY_INDEX.write_text("old index")
    library.migrate_legacy()
    assert "old.txt" in names(s.one)
    assert "General" in [x["name"] for x in db.list_subjects(s.one)]
    assert list(ingest.LEGACY_DIR.iterdir()) == []
    assert not ingest.LEGACY_INDEX.exists()
    assert "old.txt" in sources(retriever.search(s.one, "rdf triples", 3))
    assert names(s.two) == ["other.txt"]

    builds = []
    monkeypatch.setattr(retriever, "build_index", builds.append)
    library.migrate_legacy()
    assert builds == []                 # nothing left to move
