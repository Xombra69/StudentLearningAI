import streamlit as st

from database import db
from rag import library

ICONS = {"pdf": "📕", "docx": "📘", "txt": "📄", "md": "📝"}


def clean_name(text):
    return "".join(c for c in text if c.isalnum() or c in " -_").strip()


def new_subject_form(student_id, key):
    with st.form(key, clear_on_submit=True, border=False):
        name = st.text_input("Subject name", placeholder="e.g. Social Network Analysis")
        if st.form_submit_button("Create subject", type="primary"):
            name = name.strip()
            if not name:
                st.error("Enter a subject name.")
            elif name.casefold() in {s["name"].casefold() for s in db.list_subjects(student_id)}:
                st.error(f"You already have a subject called {name}.")
            else:
                # Picked up before the dropdown is drawn on the next run
                st.session_state["library_subject_new"] = db.add_subject(student_id, name)
                st.rerun()


def add_section(student_id, subjects):
    """Upload files or paste notes into a chosen subject."""
    with st.container(border=True):
        left, right = st.columns([3, 1], vertical_alignment="bottom")
        names = {s["id"]: s["name"] for s in subjects}
        newest = st.session_state.pop("library_subject_new", None)
        if newest in names:
            st.session_state["library_subject"] = newest
        if st.session_state.get("library_subject") not in names:
            st.session_state.pop("library_subject", None)
        subject_id = left.selectbox("Add to subject", list(names), format_func=names.get,
                                    key="library_subject")
        with right.popover("New subject", icon=":material/add:", width="stretch"):
            new_subject_form(student_id, "new_subject_inline")

        upload_tab, paste_tab = st.tabs(["⬆️ Upload files", "📝 Paste notes"])
        new_files = []
        with upload_tab, st.form("upload", clear_on_submit=True, border=False):
            files = st.file_uploader("Drag your notes here", type=list(library.TYPES),
                                     accept_multiple_files=True)
            if st.form_submit_button("Add to library", type="primary"):
                new_files = [(f.name, f.getvalue()) for f in files]
        with paste_tab, st.form("paste", clear_on_submit=True, border=False):
            title = st.text_input("Title")
            text = st.text_area("Notes", height=200)
            if st.form_submit_button("Save notes", type="primary"):
                safe = clean_name(title)
                if safe and text.strip():
                    new_files = [(safe + ".txt", text.encode("utf-8"))]
                else:
                    st.error("Enter a title and some notes")
        for name, data in new_files:
            with st.spinner(f"Reading {name}..."):
                ok, message = library.add_file(student_id, subject_id, name, data)
            (st.success if ok else st.error)(message)


def show_subject(student_id, subject, subjects):
    files = library.files_of(student_id, subject["id"])
    with st.expander(f"📚 {subject['name']} · {len(files)} file{'s' * (len(files) != 1)}",
                     expanded=bool(files)):
        if not files:
            st.caption("No files yet. Add some above.")
        others = {s["id"]: s["name"] for s in subjects if s["id"] != subject["id"]}
        for f in files:
            left, middle, right = st.columns([7, 1, 1], vertical_alignment="center")
            left.markdown(f"{ICONS[f['kind']]} **{f['name']}**  \n"
                          f":gray[{f['kind'].upper()} · {max(1, round(f['size'] / 1024))} KB]")
            if others:
                with middle.popover("", icon=":material/drive_file_move:",
                                    help="Move to another subject"):
                    target = st.selectbox("Move to", list(others), format_func=others.get,
                                          key=f"to-{subject['id']}-{f['name']}")
                    if st.button("Move", key=f"mv-{subject['id']}-{f['name']}"):
                        ok, message = library.move_file(
                            student_id, subject["id"], target, f["name"])
                        if ok:
                            st.rerun()
                        st.error(message)
            with right.popover("", icon=":material/delete:", help="Remove"):
                st.write(f"Remove **{f['name']}**?")
                if st.button("Remove", type="primary",
                             key=f"rm-{subject['id']}-{f['name']}"):
                    library.remove_file(student_id, subject["id"], f["name"])
                    st.rerun()
        with st.popover("Rename or delete this subject", icon=":material/settings:"):
            with st.form(f"rename-{subject['id']}", border=False):
                name = st.text_input("Name", value=subject["name"])
                if st.form_submit_button("Rename"):
                    taken = {s["name"].casefold() for s in db.list_subjects(student_id)
                             if s["id"] != subject["id"]}
                    if name.strip() and name.strip().casefold() not in taken:
                        db.rename_subject(subject["id"], name.strip())
                        st.rerun()
                    else:
                        st.error("Choose a name you are not already using.")
            st.divider()
            st.write(f"Deleting removes the subject and its {len(files)} file(s).")
            if st.button("Delete subject", type="primary", key=f"del-{subject['id']}"):
                library.delete_subject(student_id, subject["id"])
                st.rerun()


def show():
    st.header(":material/library_books: My Library")
    st.caption("Your own study material, organised by subject. Notes, Chat, Quiz "
               "and your planner all read from here.")
    student_id = st.session_state.student_id

    subjects = db.list_subjects(student_id)
    if not subjects:
        with st.container(border=True):
            st.subheader("Create your first subject")
            st.write("Subjects keep your files organised, for example one for each "
                     "course you are studying.")
            new_subject_form(student_id, "first_subject")
        return

    add_section(student_id, subjects)
    st.subheader("Your subjects")
    for subject in subjects:
        show_subject(student_id, subject, subjects)
