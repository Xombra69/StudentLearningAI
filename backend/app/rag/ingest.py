from io import BytesIO

from docx import Document
from docx.table import Table
from pypdf import PdfReader

from app import storage
from app.database import db


def read_docx(file):
    """Return the paragraphs and table rows of a Word file, in order."""
    lines = []
    for block in Document(file).iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                # Merged cells repeat their text, so keep each value once
                cells = dict.fromkeys(cell.text.strip() for cell in row.cells)
                lines.append(" | ".join(c for c in cells if c))
        else:
            lines.append(block.text)
    return "\n".join(line for line in lines if line.strip())


def read_pages(kind, data):
    """The text of each page of a file."""
    if kind == "pdf":
        texts = [page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages]
    elif kind == "docx":
        texts = [read_docx(BytesIO(data))]      # Word files are treated as one page
    else:
        texts = [data.decode("utf-8", errors="replace")]
    # PostgreSQL cannot store zero characters or half characters, which some PDFs contain
    return [text.replace("\0", "").encode("utf-8", "replace").decode("utf-8").strip()
            for text in texts]


def load_pages(student_id, subject_id=None, names=None):
    """The text of every page in a student's library, or of one subject or some files."""
    return [{"source": d["name"], "subject_id": d["subject_id"], "page": number, "text": text}
            for d in db.list_documents(student_id, subject_id) if names is None or d["name"] in names
            for number, text in enumerate(read_pages(d["kind"], storage.read(d["storage_path"])),
                                          start=1)]
