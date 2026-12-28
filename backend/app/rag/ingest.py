from docx import Document
from docx.table import Table
from pypdf import PdfReader

from app.config import BASE_DIR

LIBRARY_DIR = BASE_DIR / "data" / "libraries"          # data/libraries/<student>/<subject>/
LEGACY_DIR = BASE_DIR / "data" / "knowledge_base"      # the old shared library
LEGACY_INDEX = BASE_DIR / "data" / "index.npz"


def student_dir(student_id):
    return LIBRARY_DIR / str(student_id)


def subject_dir(student_id, subject_id):
    return student_dir(student_id) / str(subject_id)


def read_docx(path):
    """Return the paragraphs and table rows of a Word file, in order."""
    lines = []
    for block in Document(path).iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                # Merged cells repeat their text, so keep each value once
                cells = dict.fromkeys(cell.text.strip() for cell in row.cells)
                lines.append(" | ".join(c for c in cells if c))
        else:
            lines.append(block.text)
    return "\n".join(line for line in lines if line.strip())


def load_pages(student_id, subject_id=None):
    """Return the text of every page in a student's library (or one subject)."""
    root = student_dir(student_id)
    if not root.exists():
        return []
    if subject_id is not None:
        folders = [subject_dir(student_id, subject_id)]
    else:
        folders = sorted((p for p in root.iterdir() if p.is_dir() and p.name.isdigit()),
                         key=lambda p: int(p.name))
    pages = []
    for folder in folders:
        if not folder.exists():
            continue
        for path in sorted(folder.iterdir()):
            suffix = path.suffix.lower()
            if suffix == ".pdf":
                texts = [page.extract_text() or "" for page in PdfReader(path).pages]
            elif suffix == ".docx":
                texts = [read_docx(path)]  # Word files are treated as one page
            elif suffix in (".txt", ".md"):
                texts = [path.read_text(encoding="utf-8", errors="replace")]
            else:
                continue
            for number, text in enumerate(texts, start=1):
                pages.append({"source": path.name, "subject_id": int(folder.name),
                              "page": number, "text": text.strip()})
    return pages
