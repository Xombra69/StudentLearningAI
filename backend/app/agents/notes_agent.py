from app.rag import retriever
from app.rag.ingest import load_pages
from app.utils.llm_client import ask_llm

PART_SIZE = 30_000   # characters sent to the AI at once
MAX_PARTS = 4

INSTRUCTIONS = (
    "Write clear study notes in Markdown using ONLY the study material below. "
    "Use ## headings for each topic, short bullet points, **bold** key terms, "
    "and a 'Key definitions' list and a 'Remember' list where useful. "
    "Include every important fact, formula and example. "
    "Do not add outside information, a main title, or phrases like "
    "'the material says'."
)


def split_text(text, size=PART_SIZE):
    parts = []
    while text:
        if len(text) <= size:
            parts.append(text)
            break
        cut = text.rfind("\n", 0, size)
        if cut < size // 2:
            cut = text.rfind(" ", 0, size)
        if cut <= 0:
            cut = size
        parts.append(text[:cut])
        text = text[cut:].lstrip()
    return parts


def get_material(student_id, sources, topic="", subject_id=None):
    """Return the text to summarise: the best passages on a topic, or everything.

    sources is a list of file names, or None for every file."""
    if topic.strip():
        found = retriever.search(student_id, topic, top_k=60, subject_id=subject_id)
        chosen = [c["text"] for c in found if sources is None or c["source"] in sources][:12]
        return "\n\n".join(chosen)
    return "\n\n".join(p["text"] for p in load_pages(student_id, subject_id)
                        if sources is None or p["source"] in sources)


def generate_notes(student_id, sources, topic="", progress=None, subject_id=None):
    """Return (notes, truncated). truncated is True if the material was too long."""
    material = get_material(student_id, sources, topic, subject_id).strip()
    if not material:
        return "", False
    parts = split_text(material)
    truncated = len(parts) > MAX_PARTS
    parts = parts[:MAX_PARTS]
    focus = f"Focus on: {topic.strip()}.\n" if topic.strip() else ""
    notes = []
    for number, part in enumerate(parts, start=1):
        if progress:
            progress(number, len(parts))
        notes.append(
            ask_llm(f"{INSTRUCTIONS}\n{focus}\nStudy material:\n{part}", timeout=90).strip())
    return "\n\n".join(notes), truncated
