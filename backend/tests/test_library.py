from io import BytesIO
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from docx import Document

from app import storage
from app.core.errors import RuleError
from app.database import db
from app.rag import ingest, library, retriever
from tests.database import add_student


def names(student_id, subject_id=None):
    return [f["name"] for f in library.list_files(student_id, subject_id)]


def sources(found):
    return sorted({p["source"] for p in found})


@pytest.fixture
def shelves(sid):
    """Two subjects with one file each, and a second student with one file."""
    class S:
        one, two = sid, add_student("Two", "BSc")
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


def word_file(text="Trees are graphs.", **extra):
    file, out = BytesIO(), BytesIO()
    document = Document()
    document.add_paragraph(text)
    document.save(file)
    with ZipFile(file) as old, ZipFile(out, "w", ZIP_DEFLATED) as new:
        for name in old.namelist():
            new.writestr(name, old.read(name))
        for name, size in extra.items():
            new.writestr(name.replace("__", "/"), bytes(size))
    return out.getvalue()


@pytest.mark.parametrize("name, data", [
    ("text.docx", word_file(word__more=ingest.MAX_WORD_TEXT + 1)),
    ("pictures.docx", word_file(word__media__a=ingest.MAX_UNPACKED + 1)),
    ("long.txt", b"a " * ingest.MAX_LETTERS)])
def test_files_that_would_stop_the_server_are_refused(shelves, monkeypatch, name, data):
    """The first two are under 100 KB, but unpack to far more."""
    monkeypatch.setattr(ingest, "Document", lambda file: pytest.fail("It was opened"))
    added, message = library.add_file(shelves.one, shelves.graphs, name, data)
    assert (added, message) == (False, f"Could not add {name}: {ingest.TOO_LONG}")


def test_tables_with_merged_cells():
    document, file = Document(), BytesIO()
    table = document.add_table(3, 3)
    for row, values in zip(table.rows, (("Tree", "Parts", ""), ("", "Root", "1"), ("", "Leaf", "2"))):
        for cell, value in zip(row.cells, values):
            cell.text = value
    table.cell(0, 0).merge(table.cell(2, 0))
    table.cell(0, 1).merge(table.cell(0, 2))
    document.save(file)
    assert ingest.read_pages("docx", file.getvalue()) == [
        "Tree | Parts\nTree | Root | 1\nTree | Leaf | 2"]


def test_a_cell_that_claims_to_be_enormous_is_harmless():
    document, file = Document(), BytesIO()
    cell = document.add_table(1, 1).cell(0, 0)
    cell.text = "hello"
    cell._tc.grid_span = 2_000_000_000
    document.save(file)
    assert ingest.read_pages("docx", file.getvalue()) == ["hello"]


def test_a_word_file_with_pictures_is_fine(shelves):
    data = word_file(word__media__a=ingest.MAX_WORD_TEXT + 1)
    assert library.add_file(shelves.one, shelves.graphs, "ok.docx", data)[0]


def test_a_pdf_that_is_too_long_is_refused(monkeypatch):
    class Page:
        def extract_text(self):
            return "a" * 1_000_000
    pages = [Page()] * 50
    monkeypatch.setattr(ingest, "PdfReader", lambda file: SimpleNamespace(pages=pages))
    with pytest.raises(RuleError, match="too long"):
        ingest.read_pages("pdf", b"")
    pages[:] = [None] * (ingest.MAX_PAGES + 1)          # refused before a page is read
    with pytest.raises(RuleError, match="too long"):
        ingest.read_pages("pdf", b"")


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
        assert text in [p["text"] for p in ingest.load_pages(s.one, subject)]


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


def test_an_empty_library_does_not_load_the_model(sid, monkeypatch):
    monkeypatch.setattr(retriever, "get_model", None)
    assert retriever.search(sid, "file", 3) == []


def test_files_leave_storage_with_their_record(shelves):
    def stored():
        return sorted(p.read_bytes()[:7] for p in storage.FILES_DIR.rglob("*") if p.is_file())

    s = shelves
    assert stored() == [b"A graph", b"Boil ri", b"Social "]
    library.remove_file(s.one, s.cooking, "cooking.txt")
    library.add_file(s.one, s.graphs, "GRAPHS.txt", b"Refused: the same name")
    assert stored() == [b"A graph", b"Social "]
    library.delete_subject(s.one, s.graphs)
    assert stored() == [b"Social "]


def test_a_file_is_not_kept_if_its_record_cannot_be_saved(shelves, monkeypatch):
    before = sorted(storage.FILES_DIR.rglob("*"))

    def fail(*args):
        raise RuntimeError

    monkeypatch.setattr(db, "add_document", fail)
    with pytest.raises(RuntimeError):
        library.add_file(shelves.one, shelves.graphs, "new.txt", b"New text")
    assert sorted(storage.FILES_DIR.rglob("*")) == before


def test_text_the_database_cannot_store_is_cleaned(sid):
    subject = db.add_subject(sid, "Odd")
    assert library.add_file(sid, subject, "odd.txt", b"Zero\0 bytes \xff here")[0]
    assert retriever.search(sid, "zero", 1)[0]["text"] == "Zero bytes \ufffd here"


def test_a_question_without_words_still_works(shelves):
    assert retriever.search(shelves.one, "???", 1)[0]["score"] == 0.0
