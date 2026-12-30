from io import BytesIO
from zipfile import ZipFile

from docx import Document
from docx.table import Table, _Cell
from pypdf import PdfReader

from app import storage
from app.core.errors import RuleError
from app.database import db

# A tiny file can unpack to gigabytes and stop the server, so size is checked before reading.
# A Word file's text needs about 17 times its unpacked size in memory
MAX_UNPACKED = 40 * 1024 * 1024
MAX_WORD_TEXT = 10 * 1024 * 1024
MAX_PAGES = 1000
MAX_LETTERS = 1_500_000         # about 600 full pages
TOO_LONG = "it is too long. Split it into smaller files"


def check_word_file(data):
    with ZipFile(BytesIO(data)) as file:
        parts = file.infolist()     # reading a part stops at the size given here
    if (sum(p.file_size for p in parts) > MAX_UNPACKED
            or sum(p.file_size for p in parts if not p.filename.startswith("word/media/"))
            > MAX_WORD_TEXT):
        raise RuleError(TOO_LONG)


def read_pdf(data):
    pages = PdfReader(BytesIO(data)).pages
    if len(pages) > MAX_PAGES:
        raise RuleError(TOO_LONG)
    texts, letters = [], 0
    for page in pages:
        texts.append(page.extract_text() or "")
        letters += len(texts[-1])
        if letters > MAX_LETTERS:
            raise RuleError(TOO_LONG)
    return texts


def read_rows(table):
    """The text of each row. A cell merged with the one above it repeats that text.

    row.cells is not used: it copies a cell once for every column the cell says it covers,
    and a harmful file can say millions."""
    above = {}
    for row in table._tbl.tr_lst:
        column, cells = 0, {}
        for cell in row.tc_lst:
            merged = cell.vMerge == "continue"
            cells[column] = above.get(column, "") if merged else _Cell(cell, table).text.strip()
            column += cell.grid_span
        above = cells
        # A value that appears twice in a row is kept once
        yield " | ".join(text for text in dict.fromkeys(cells.values()) if text)


def read_docx(file):
    """Return the paragraphs and table rows of a Word file, in order."""
    lines = []
    for block in Document(file).iter_inner_content():
        if isinstance(block, Table):
            lines.extend(read_rows(block))
        else:
            lines.append(block.text)
    return "\n".join(line for line in lines if line.strip())


def read_pages(kind, data):
    """The text of each page of a file."""
    if kind == "pdf":
        texts = read_pdf(data)
    elif kind == "docx":
        check_word_file(data)
        texts = [read_docx(BytesIO(data))]      # Word files are treated as one page
    else:
        texts = [data.decode("utf-8", errors="replace")]
    if sum(map(len, texts)) > MAX_LETTERS:
        raise RuleError(TOO_LONG)
    # PostgreSQL cannot store zero characters or half characters, which some PDFs contain
    return [text.replace("\0", "").encode("utf-8", "replace").decode("utf-8").strip()
            for text in texts]


def load_pages(student_id, subject_id=None, names=None):
    """The text of every page in a student's library, or of one subject or some files."""
    return [{"source": d["name"], "subject_id": d["subject_id"], "page": number, "text": text}
            for d in db.list_documents(student_id, subject_id) if names is None or d["name"] in names
            for number, text in enumerate(read_pages(d["kind"], storage.read(d["storage_path"])),
                                          start=1)]
