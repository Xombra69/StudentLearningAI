import re
import tempfile
import zlib
from pathlib import Path

import numpy as np
from streamlit.testing.v1 import AppTest

from database import db
from rag import ingest, library, retriever


class FakeModel:
    def vector(self, text):
        v = np.zeros(64)
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            v[zlib.crc32(word.encode()) % 64] += 1
        return v

    def embed(self, texts):
        return [self.vector(t) for t in texts]

    def query_embed(self, question):
        return [self.vector(question)]


def page():
    from ui import library_view
    library_view.show()


def cooking_id(sid):
    return next(s["id"] for s in db.list_subjects(sid) if s["name"] == "Cooking")


def button(app, label):
    return next(b for b in app.button if b.label == label)


def field(app, label):
    return next(t for t in app.text_input if t.label == label)


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    ingest.LIBRARY_DIR = root / "libraries"
    retriever.INDEX_DIR = root / "indexes"
    retriever.get_model = FakeModel
    db.DB_PATH = root / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")

    app = AppTest.from_function(page, default_timeout=30)
    app.session_state["student_id"] = sid
    app.run()
    print("Errors on open:", len(app.exception))
    print("First screen asks for a subject:", [s.value for s in app.subheader])

    field(app, "Subject name").set_value("Graphs")
    button(app, "Create subject").click()
    app.run()
    print("Subject created:", [s["name"] for s in db.list_subjects(sid)])
    print("Now showing:", [s.value for s in app.subheader])

    app.text_input[1].set_value("Basics")      # the Title box in the Paste tab
    app.text_area[0].set_value("A graph has nodes and edges.")
    button(app, "Save notes").click()
    app.run()
    print("Errors after saving notes:", len(app.exception))
    print("Files in Graphs:", [f["name"] for f in library.list_files(sid)])

    print("Duplicate name:", end=" ")
    app.text_input[1].set_value("Basics")
    app.text_area[0].set_value("Again")
    button(app, "Save notes").click()
    app.run()
    print([e.value for e in app.error])

    field(app, "Subject name").set_value("Graphs")
    button(app, "Create subject").click()
    app.run()
    print("Duplicate subject refused:", [e.value for e in app.error][-1])

    field(app, "Subject name").set_value("Cooking")
    button(app, "Create subject").click()
    app.run()
    print("Two subjects:", [s["name"] for s in db.list_subjects(sid)])
    button(app, "Move").click()
    app.run()
    print("Moved to Cooking:", [(f["subject_id"] == cooking_id(sid), f["name"])
                                for f in library.list_files(sid)], "| errors:", len(app.exception))

    print("New subject is selected for adding:", app.selectbox[0].value == cooking_id(sid))
    print("Dropdown:", [e.label for e in app.expander])
    next(b for b in app.button if b.label == "Remove").click()
    app.run()
    print("After Remove:", [f["name"] for f in library.list_files(sid)],
          "| search finds:", retriever.search(sid, "graph", 3))

    next(t for t in app.text_input if t.label == "Name").set_value("Graph Theory")
    button(app, "Rename").click()
    app.run()
    print("Renamed:", [s["name"] for s in db.list_subjects(sid)])

    button(app, "Delete subject").click()
    app.run()
    print("Deleted:", db.list_subjects(sid), "| errors:", len(app.exception))
