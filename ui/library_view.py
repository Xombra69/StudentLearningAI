from pathlib import Path

import streamlit as st

from rag.ingest import KNOWLEDGE_DIR, load_pages
from rag.retriever import build_index

TYPES = ["pdf", "docx", "txt", "md"]
ICONS = {"pdf": "📕", "docx": "📘", "txt": "📄", "md": "📝"}


def add_file(name, data):
    path = KNOWLEDGE_DIR / Path(name).name
    if path.exists():
        return False, f"{path.name} is already in the library"
    path.write_bytes(data)
    try:
        if not any(p["text"] for p in load_pages() if p["source"] == path.name):
            raise ValueError("no readable text (is it a scanned PDF?)")
        build_index()
    except Exception as error:
        path.unlink()
        return False, f"Could not add {path.name}: {error}"
    return True, f"Added {path.name}"


def show():
    st.header(":material/library_books: My Library")
    st.caption("Everything you add here is used by Notes, Chat and Quiz.")
    upload_tab, paste_tab = st.tabs(["⬆️ Upload files", "📝 Paste notes"])
    new_files = []

    with upload_tab, st.form("upload", clear_on_submit=True):
        files = st.file_uploader("Drag your notes here", type=TYPES,
                                 accept_multiple_files=True)
        if st.form_submit_button("Add to library", type="primary"):
            new_files = [(f.name, f.getvalue()) for f in files]

    with paste_tab, st.form("paste", clear_on_submit=True):
        title = st.text_input("Title")
        text = st.text_area("Notes", height=200)
        if st.form_submit_button("Save notes", type="primary"):
            safe = "".join(c for c in title if c.isalnum() or c in " -_").strip()
            if safe and text.strip():
                new_files = [(safe + ".txt", text.encode("utf-8"))]
            else:
                st.error("Enter a title and some notes")

    for name, data in new_files:
        with st.spinner(f"Reading {name}..."):
            ok, message = add_file(name, data)
        (st.success if ok else st.error)(message)

    paths = sorted((p for p in KNOWLEDGE_DIR.iterdir()
                    if p.suffix.lower().lstrip(".") in TYPES), key=lambda p: p.name)
    st.subheader(f"In your library: {len(paths)}")
    if not paths:
        st.info("Your library is empty. Upload a file or paste notes above to get started.")
    for path in paths:
        with st.container(border=True):
            left, right = st.columns([8, 1], vertical_alignment="center")
            kind = path.suffix.lower().lstrip(".")
            left.markdown(f"{ICONS[kind]} **{path.name}**  \n"
                          f":gray[{kind.upper()} · {max(1, round(path.stat().st_size / 1024))} KB]")
            if len(paths) == 1:
                continue  # the search index needs at least one file
            with right.popover("", icon=":material/delete:", help="Remove"):
                st.write(f"Remove **{path.name}** from your library?")
                if st.button("Remove", type="primary", key=f"rm-{path.name}"):
                    path.unlink()
                    build_index()
                    st.rerun()
