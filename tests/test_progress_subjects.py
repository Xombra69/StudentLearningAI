from database import db
from rag import retriever
from tests.helpers import on_page, values


def page():
    from ui import progress_view
    progress_view.show()


def test_progress_can_be_filtered_by_subject(sid, open_page, monkeypatch):
    searched = []
    monkeypatch.setattr(retriever, "search",
                        lambda student_id, question, top_k=3, subject_id=None: (
                            searched.append(subject_id)
                            or [{"source": "notes.docx", "score": 0.9}]))
    graphs, cooking = db.add_subject(sid, "Graphs"), db.add_subject(sid, "Cooking")
    db.add_quiz_result(sid, "Nodes", 2, 5, [("Q1", "a", "b")], graphs)
    db.add_quiz_result(sid, "Nodes", 3, 5, [("Q2", "a", "b")], graphs)
    db.add_quiz_result(sid, "Rice", 5, 5, [], cooking)
    db.add_task(sid, "Revise graphs", "2031-01-01", 50, graphs)
    db.add_task(sid, "Boil rice", "2031-01-01", 25, cooking)

    def shown():
        assert not app.exception
        return ([b.text for b in app.progress if "correct" in b.text],
                [t for t in ("Boil rice", "Revise graphs") if on_page(app, t)],
                values(app.warning))

    recurring = ["Recurring mistakes in: Nodes"]
    app = open_page(page)
    assert app.selectbox[0].options == ["All subjects", "Cooking", "Graphs"]
    assert shown() == (["50% · 5 of 10 correct", "100% · 5 of 5 correct"],
                       ["Boil rice", "Revise graphs"], recurring)
    app.selectbox[0].select_index(2).run()
    assert shown() == (["50% · 5 of 10 correct"], ["Revise graphs"], recurring)
    assert searched[-1] == graphs
    app.selectbox[0].select_index(1).run()
    assert shown() == (["100% · 5 of 5 correct"], ["Boil rice"], [])
