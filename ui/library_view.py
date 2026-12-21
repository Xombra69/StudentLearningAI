from pathlib import Path

import streamlit as st

from rag.ingest import KNOWLEDGE_DIR, load_pages
from rag.retriever import build_index

TYPES = ["pdf", "docx", "txt", "md"]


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
    st.header("📚 My Library")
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

    names = sorted(p.name for p in KNOWLEDGE_DIR.iterdir()
                   if p.suffix.lower().lstrip(".") in TYPES)
    st.subheader(f"In your library: {len(names)}")
    for name in names:
        with st.container(border=True):
            st.write("📄 " + name)

    if len(names) > 1:
        chosen = st.selectbox("Remove a file", names, index=None)
        if st.button("Remove") and chosen:
            (KNOWLEDGE_DIR / chosen).unlink()
            build_index()
            st.rerun()