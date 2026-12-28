from database import db
from rag import library, retriever
from tests.helpers import button, click, labelled, values


def page():
    from ui import library_view
    library_view.show()


def test_managing_the_library(sid, open_page):
    def subjects():
        return {s["name"]: s["id"] for s in db.list_subjects(sid)}

    def files():
        return [(f["subject_id"], f["name"]) for f in library.list_files(sid)]

    def create(name):
        labelled(app, "text_input", "Subject name").set_value(name)
        click(app, button(app, "Create subject"))

    def paste(text):
        app.text_input[1].set_value("Basics")       # the Title box in the Paste tab
        app.text_area[0].set_value(text)
        click(app, button(app, "Save notes"))

    app = open_page(page)
    assert values(app.subheader) == ["Create your first subject"]
    create("Graphs")
    assert list(subjects()) == ["Graphs"]
    assert values(app.subheader) == ["Your subjects"]

    paste("A graph has nodes and edges.")
    assert files() == [(subjects()["Graphs"], "Basics.txt")]
    paste("Again")
    assert values(app.error) == ["Basics.txt is already in this subject"]
    create("Graphs")
    assert values(app.error)[-1] == "You already have a subject called Graphs."

    create("Cooking")
    assert list(subjects()) == ["Cooking", "Graphs"]
    click(app, button(app, "Move"))
    cooking = subjects()["Cooking"]
    assert files() == [(cooking, "Basics.txt")]
    assert app.selectbox[0].value == cooking        # new subject is selected for adding
    assert [e.label for e in app.expander] == ["📚 Cooking · 1 file", "📚 Graphs · 0 files"]

    click(app, button(app, "Remove"))
    assert files() == []
    assert retriever.search(sid, "graph", 3) == []
    labelled(app, "text_input", "Name").set_value("Graph Theory")
    click(app, button(app, "Rename"))
    assert list(subjects()) == ["Graph Theory", "Graphs"]
    click(app, button(app, "Delete subject"))
    assert list(subjects()) == ["Graphs"]
