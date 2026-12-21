from docx import Document
from docx.table import Table
from pypdf import PdfReader

from config import BASE_DIR

KNOWLEDGE_DIR = BASE_DIR / "data" / "knowledge_base"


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


def load_pages():
    """Return the text of every page, with its source file and page number."""
    pages = []
    for path in sorted(KNOWLEDGE_DIR.iterdir()):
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
            pages.append({"source": path.name, "page": number, "text": text.strip()})
    return pages


if __name__ == "__main__":
    pages = load_pages()
    if not pages:
        print("No study files found")
    for name in sorted({p["source"] for p in pages}):
        own = [p for p in pages if p["source"] == name]
        characters = sum(len(p["text"]) for p in own)
        print(f"{name}: {len(own)} pages, {characters} characters")