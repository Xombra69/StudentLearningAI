import tempfile
import re
import zlib
from pathlib import Path

import numpy as np

from database import db
from rag import ingest, library, retriever


class FakeModel:
    """Tiny stand-in for the embedding model so this test needs no download."""

    def vector(self, text):
        v = np.zeros(64)
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            v[zlib.crc32(word.encode()) % 64] += 1
        return v

    def embed(self, texts):
        return [self.vector(t) for t in texts]

    def query_embed(self, question):
        return [self.vector(question)]


def sources(found):
    return sorted({p["source"] for p in found})


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    ingest.LIBRARY_DIR = root / "libraries"
    ingest.LEGACY_DIR = root / "knowledge_base"
    ingest.LEGACY_INDEX = root / "index.npz"
    retriever.INDEX_DIR = root / "indexes"
    retriever.get_model = FakeModel
    db.DB_PATH = root / "test.db"
    db.init_db()

    one, two = db.add_student("One", "BSc"), db.add_student("Two", "BSc")
    graphs = db.add_subject(one, "Graphs")
    cooking = db.add_subject(one, "Cooking")
    other = db.add_subject(two, "Graphs")

    print("--- Separate libraries ---")
    print(library.add_file(one, graphs, "graphs.txt",
                           b"A graph has nodes and edges. Nodes are joined by edges."))
    print(library.add_file(one, cooking, "cooking.txt",
                           b"Boil rice in water. Rice needs water and heat."))
    print(library.add_file(two, other, "other.txt",
                           b"Social networks link people. People are nodes."))
    print("Profile 1 files:", [f["name"] for f in library.list_files(one)])
    print("Profile 2 files:", [f["name"] for f in library.list_files(two)])
    print("Profile 1 sees:", sources(retriever.search(one, "water rice", top_k=10)))
    print("Profile 2 sees:", sources(retriever.search(two, "water rice", top_k=10)))

    print("--- Subjects filter the search ---")
    print("All subjects, 'water':", retriever.search(one, "water", 1)[0]["source"])
    print("Only Graphs, 'water':", sources(retriever.search(one, "water", 5, graphs)))
    print("Empty subject:", retriever.search(one, "water", 5, db.add_subject(one, "Empty")))

    print("--- Adding files is checked ---")
    print(library.add_file(one, graphs, "graphs.txt", b"again"))
    print(library.add_file(one, graphs, "empty.txt", b"   "))
    print(library.add_file(one, graphs, "picture.png", b"x"))
    print("Files after bad adds:", [f["name"] for f in library.list_files(one, graphs)])

    print("--- Moving a file between subjects ---")
    print(library.move_file(one, cooking, graphs, "cooking.txt"))
    print("Now in Graphs:", [f["name"] for f in library.list_files(one, graphs)])
    print("Search in Graphs finds it:", sources(retriever.search(one, "rice", 5, graphs)))
    library.add_file(one, graphs, "same.txt", b"A file in Graphs.")
    library.add_file(one, cooking, "same.txt", b"A file in Cooking.")
    print("Same name in both:", library.move_file(one, graphs, cooking, "same.txt"))
    print("Nothing was lost:", [f["name"] for f in library.list_files(one, cooking)])
    library.move_file(one, graphs, cooking, "cooking.txt")

    print("--- Removing ---")
    library.remove_file(one, cooking, "same.txt")
    print("After removing same.txt from Cooking:",
          [f["name"] for f in library.list_files(one, cooking)],
          "| still in Graphs:", [f["name"] for f in library.list_files(one, graphs)])
    library.delete_subject(one, graphs)
    print("After deleting Graphs:", [s["name"] for s in db.list_subjects(one)],
          "| searchable:", sources(retriever.search(one, "rice", 5)))
    print("Profile 2 unaffected:", sources(retriever.search(two, "people", 5)))

    print("--- An empty library has no index ---")
    three = db.add_student("Three", "BSc")
    solo = db.add_subject(three, "Solo")
    library.add_file(three, solo, "only.txt", b"Just one small file.")
    print("Index exists:", retriever.index_path(three).exists())
    library.remove_file(three, solo, "only.txt")
    print("After removing it:", retriever.search(three, "file", 3),
          "| index exists:", retriever.index_path(three).exists())

    print("--- Moving the old shared library ---")
    ingest.LEGACY_DIR.mkdir()
    (ingest.LEGACY_DIR / "old.txt").write_text("Old shared notes about rdf triples.")
    ingest.LEGACY_INDEX.write_text("old index")
    library.migrate_legacy()
    print("Owner is first profile:", [(f["name"]) for f in library.list_files(one)])
    print("Subject created:", [s["name"] for s in db.list_subjects(one) if s["name"] == "General"])
    print("Old folder empty:", list(ingest.LEGACY_DIR.iterdir()),
          "| old index removed:", not ingest.LEGACY_INDEX.exists())
    print("Searchable:", sources(retriever.search(one, "rdf triples", 3)))
    builds = []
    real_build = retriever.build_index
    retriever.build_index = lambda sid: builds.append(sid) or real_build(sid)
    library.migrate_legacy()
    print("Second run rebuilds the index:", bool(builds))
    print("Profile 2 library unchanged:", [f["name"] for f in library.list_files(two)])
