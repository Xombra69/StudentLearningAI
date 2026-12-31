"""Library, notes, chat, quizzes and suggestions through the API, with a pretend AI."""
import json

import pytest
from psycopg import OperationalError

from app import storage
from app.agents import notes_agent, quiz_agent, retrieval_agent, subject_planner
from app.database import db
from app.rag import ingest, library, retriever
from app.services import quizzes
from tests.test_api import ok

TEXT = b"A graph has nodes and edges. Nodes are joined by edges."


@pytest.fixture
def graphs(sid):
    return db.add_subject(sid, "Graphs")


@pytest.fixture
def material(sid, graphs):
    assert library.add_file(sid, graphs, "graphs.txt", TEXT)[0]
    return graphs


@pytest.fixture
def ai(monkeypatch):
    """Replies are given in order. Keeps every prompt."""
    class AI:
        replies, prompts = [], []

    AI.replies, AI.prompts = [], []

    def ask(prompt, timeout=30):
        AI.prompts.append(prompt)
        reply = AI.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    for agent in (notes_agent, quiz_agent, retrieval_agent, subject_planner):
        monkeypatch.setattr(agent, "ask_llm", ask)
    return AI


def questions(count):
    return json.dumps([{"question": f"Unique {n} zeta{n} word{n}?",
                        "options": ["right", "b", "c", "d"], "answer": "right",
                        "explanation": f"Because {n}."} for n in range(count)])


# ---- Library ----

def upload(finish, subject, *files):
    return finish("POST", f"/subjects/{subject}/files", files=[("files", f) for f in files])


def test_uploading_searching_moving_and_removing(api, sid, graphs, finish):
    job = upload(finish, graphs, ("graphs.txt", TEXT), ("empty.txt", b"  "),
                 ("broken.pdf", b"not a pdf"))
    assert (job["status"], job["step"], job["steps"]) == ("finished", 3, 3)
    assert [(f["name"], f["added"]) for f in job["result"]["files"]] == [
        ("graphs.txt", True), ("empty.txt", False), ("broken.pdf", False)]
    assert job["result"]["files"][2]["message"] == (
        "Could not add broken.pdf: the file could not be read")
    assert [(f["name"], f["size"]) for f in ok(api.get("/files"))] == [("graphs.txt", len(TEXT))]
    assert retriever.search(sid, "nodes", 1, graphs)

    cooking = db.add_subject(sid, "Cooking")
    ok(api.post(f"/subjects/{graphs}/files/graphs.txt/move", json={"to_subject_id": cooking}), 204)
    assert ok(api.get("/files", params={"subject_id": graphs})) == []
    assert retriever.search(sid, "nodes", 1, cooking)
    ok(api.delete(f"/subjects/{cooking}/files/graphs.txt"), 204)
    assert ok(api.get("/files")) == [] and retriever.search(sid, "nodes", 1) == []


def test_moving_onto_a_file_with_the_same_name_is_refused(api, sid, material):
    cooking = db.add_subject(sid, "Cooking")
    library.add_file(sid, cooking, "graphs.txt", b"Different text")
    ok(api.post(f"/subjects/{material}/files/graphs.txt/move", json={"to_subject_id": cooking}), 409)
    assert [p["text"] for p in ingest.load_pages(sid, cooking)] == ["Different text"]


def test_pasted_notes(api, graphs, finish):
    job = finish("POST", f"/subjects/{graphs}/pasted-notes",
                 json={"title": "My: notes", "text": "Some text"})
    assert job["result"]["files"][0]["added"]
    assert [f["name"] for f in ok(api.get("/files"))] == ["My notes.txt"]


@pytest.mark.parametrize("name", [
    "../up.txt", "..\\up.txt", "C:up.txt", "a.txt:hidden", ".hidden.txt", "a\x07.txt",
    "x" * 151 + ".txt", "program.exe", "noending", "a.txt "])
def test_unsafe_file_names_are_refused(name):
    from app.core.errors import RuleError
    with pytest.raises(RuleError):
        library.check_file(1, name, 10)


def test_upload_limits(api, sid, graphs, tmp_path, monkeypatch):
    url = f"/subjects/{graphs}/files"
    monkeypatch.setattr(library, "MAX_FILE", 100)
    ok(api.post(url, files=[("files", ("big.txt", b"x" * 101))]), 409)
    ok(api.post(url, files=[("files", (f"{n}.txt", b"x")) for n in range(6)]), 409)
    monkeypatch.setattr(library, "MAX_TOTAL", 150)
    full = api.post(url, files=[("files", ("a.txt", b"x" * 80)), ("files", ("b.txt", b"x" * 80))])
    assert "library is full" in ok(full, 409)["detail"]
    ok(api.post(url), 422)
    assert ok(api.get("/files")) == [] and not list(tmp_path.glob("uploads/*"))


def test_huge_requests_are_refused_unread(api):
    big = {"Content-Length": str(31 * 1024 * 1024), "Content-Type": "multipart/form-data; boundary=x"}
    assert api.post("/subjects/1/files", content=b"", headers=big).status_code == 413
    assert api.post("/chat", content=b"x" * (1024 * 1024 + 1)).status_code == 413
    assert api.post("/chat", content=iter([b"x"])).status_code == 411


@pytest.mark.parametrize("name", ["missing.txt", "..%5C..%5Ctest.db", "%2E%2E%2Ftest.db"])
def test_only_listed_files_can_be_removed_or_moved(api, sid, material, name):
    other = db.add_subject(sid, "Other")
    assert api.delete(f"/subjects/{material}/files/{name}").status_code == 404
    assert api.post(f"/subjects/{material}/files/{name}/move",
                    json={"to_subject_id": other}).status_code == 404
    assert len(ok(api.get("/files"))) == 1


def test_a_finished_quiz_opens_again(api, sid):
    made = db.add_quiz(sid, "Trees", 1, [{"question": "?", "options": ["a", "b"], "answer": "a",
                                          "explanation": ""}]).hex
    ok(api.post(f"/quizzes/{made}/submit", json={"answers": ["a"]}))
    listed = ok(api.get("/quizzes/history"))[0]["id"]
    assert listed == made and ok(api.get(f"/quizzes/{listed}"))["review"]["score"] == 1


def test_deleting_a_subject_keeps_quiz_history(api, sid, material):
    db.add_quiz_result(sid, "Nodes", 1, 2, [], material)
    ok(api.delete(f"/subjects/{material}"), 204)
    assert ok(api.get("/files")) == [] and ok(api.get("/subjects")) == []
    assert not [p for p in storage.FILES_DIR.rglob("*") if p.is_file()]
    assert ok(api.get("/quizzes/history"))[0]["subject_id"] is None
    assert ok(api.get("/quizzes/history"))[0]["id"] is None      # it has no questions to show


def test_only_new_text_is_embedded(sid, material, monkeypatch):
    embedded, model = [], retriever.get_model()

    class Counting:
        query_embed = model.query_embed

        def embed(self, texts, batch_size=None):
            embedded.extend(texts)
            return model.embed(texts)

    monkeypatch.setattr(retriever, "get_model", Counting)
    library.add_file(sid, material, "rice.txt", b"Boil rice in water.")
    assert embedded == ["Boil rice in water."]
    library.remove_file(sid, material, "rice.txt")
    assert len(embedded) == 1
    assert [p["source"] for p in retriever.search(sid, "rice water", 5)] == ["graphs.txt"]


# ---- Notes ----

def test_notes_are_written_saved_highlighted_and_deleted(api, material, finish, ai):
    ai.replies = ["## Graphs\n- nodes"]
    draft = finish("POST", "/notes/generate", json={"topic": "Nodes", "subject_id": material})
    assert draft["result"] == {"title": "Nodes", "content": "## Graphs\n- nodes",
                               "truncated": False}
    assert "A graph has nodes" in ai.prompts[0]
    assert ok(api.get("/notes")) == []                  # a draft is not saved by itself
    ok(api.get(f"/jobs/{draft['id']}"))                 # but a refreshed page can find it

    note = ok(api.post("/notes", json={"title": "Nodes", "content": "Text"}), 201)
    url = f"/notes/{note['id']}"
    marks = [{"start": 0, "end": 3, "style": "yellow"}, {"start": 1, "end": 4, "style": "underline"}]
    assert ok(api.put(url + "/highlights", json={"highlights": marks}))["highlights"] == marks
    assert ok(api.get(url))["highlights"] == marks
    for bad in ({"style": "<b>"}, {"start": 3}):
        ok(api.put(url + "/highlights", json={"highlights": [{**marks[0], **bad}]}), 422)
    assert [n["title"] for n in ok(api.get("/notes"))] == ["Nodes"]
    ok(api.delete(url), 204)
    ok(api.get(url), 404)


def test_notes_need_material(api, graphs):
    assert "Add study material" in ok(api.post("/notes/generate", json={}), 409)["detail"]


def test_notes_from_an_unknown_file(api, material):
    ok(api.post("/notes/generate", json={"files": ["other.txt"]}), 404)


# ---- Chat ----

def test_chat(api, material, finish, ai):
    ai.replies = ["Nodes are joined by edges."]
    job = finish("POST", "/chat", json={"question": " What is a graph? ", "detailed": False})
    assert job["result"]["answer"].startswith("Nodes are joined by edges.")
    assert "two to four sentences" in ai.prompts[0]
    history = ok(api.get("/chat"))
    assert [(m["role"], m["message"]) for m in history] == [
        ("user", "What is a graph?"), ("assistant", job["result"]["answer"])]
    ok(api.post("/chat", json={"question": "  "}), 422)


# ---- Quizzes ----

def test_quiz_answers_stay_secret_until_submission(api, sid, material, finish, ai):
    ai.replies = [questions(7)]
    job = finish("POST", "/quizzes", json={"topic": "Nodes", "count": 5, "subject_id": material})
    assert set(job["result"]) == {"quiz_id"}
    url = f"/quizzes/{job['result']['quiz_id']}"
    for response in (api.get(url), api.get("/quizzes/unfinished"), api.get(f"/jobs/{job['id']}")):
        ok(response)
        assert "Because" not in response.text and '"answer"' not in response.text
    quiz = ok(api.get(url))
    assert (len(quiz["questions"]), quiz["submitted"], quiz["review"]) == (5, False, None)

    for bad in (["right"], ["right"] * 6, ["wrong"] * 5):
        ok(api.post(url + "/submit", json={"answers": bad}), 409)
    assert ok(api.get("/quizzes/history")) == []

    done = ok(api.post(url + "/submit", json={"answers": ["right", "right", "b", None, "right"]}))
    assert (done["review"]["score"], done["review"]["percent"]) == (3, 60)
    assert done["review"]["questions"][3]["given"] is None
    assert done["review"]["questions"][0]["explanation"].startswith("Because")
    again = ok(api.post(url + "/submit", json={"answers": ["right"] * 5}), 409)
    assert "already submitted" in again["detail"]
    assert [(h["topic"], h["score"], h["subject_id"]) for h in ok(api.get("/quizzes/history"))] == [
        ("Nodes", 3, material)]
    assert ok(api.get("/quizzes/unfinished")) == []
    assert ok(api.get(url)) == done


def test_a_quiz_is_scored_once_even_if_sent_twice_at_the_same_moment(sid):
    from concurrent.futures import ThreadPoolExecutor
    from app.core.errors import RuleError
    quiz = quizzes.store(sid, "T", 1, json.loads(questions(1)))

    def send(_):
        try:
            quizzes.submit(sid, quiz, ["right"])
            return True
        except RuleError:
            return False

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(send, range(8))) == 1
    assert len(db.get_quiz_history(sid)) == 1


def test_quiz_on_a_topic_without_questions(material, finish, ai):
    ai.replies = ["[]"]
    job = finish("POST", "/quizzes", json={"topic": "Cooking"})
    assert job["status"] == "failed" and "Try another topic" in job["error"]


# ---- Suggestions ----

def test_topic_suggestions(api, material, finish, ai):
    ai.replies = ['["Nodes", "Edges"]']
    job = finish("POST", f"/subjects/{material}/suggest-topics", json={"count": 4})
    assert job["result"] == {"topics": ["Nodes", "Edges"]}


def test_next_activity_can_be_an_explanation_or_a_quiz(api, sid, material, finish, ai):
    first = finish("POST", "/next-activity", json={"minutes": 30})["result"]
    assert (first["action"], first["topic"], first["quiz_id"]) == ("Practice", None, None)

    db.add_quiz_result(sid, "Nodes", 1, 5, [("Q1", "a", "b")])
    ai.replies = ["Nodes explained."]
    second = finish("POST", "/next-activity", json={"minutes": 30})["result"]
    assert (second["action"], second["topic"]) == ("Explanation", "Nodes")
    assert second["answer"] == "Nodes explained." and second["log"]

    db.add_quiz_result(sid, "Nodes", 5, 5)
    ai.replies = [questions(6)]
    third = finish("POST", "/next-activity", json={"minutes": 15})["result"]
    assert third["action"] == "Practice" and "quiz" not in third
    assert len(ok(api.get(f"/quizzes/{third['quiz_id']}"))["questions"]) == 3


def test_advice(api, sid, material):
    db.add_quiz_result(sid, "Nodes", 1, 5, [("Q1", "a", "b")])
    advice = ok(api.get("/progress/advice"))
    assert (advice["action"], advice["topic"], advice["source"]) == (
        "Explanation", "Nodes", "graphs.txt")


def test_text_with_a_zero_character_is_refused(api):
    ok(api.post("/notes", json={"title": "T", "content": "a\0b"}), 422)
    ok(api.post("/notes", json={"title": "T", "content": "Typed: \\u0000"}), 201)


@pytest.mark.parametrize("bad", ["abc", "1", "0" * 32, "%00"])
def test_ids_that_are_not_ids_are_not_found(api, bad):
    ok(api.get(f"/jobs/{bad}"), 404)
    ok(api.get(f"/quizzes/{bad}"), 404)


def test_an_unreachable_database_is_reported(api, monkeypatch):
    def fail(*args):
        raise OperationalError("secret address")

    monkeypatch.setattr(db, "get_notes", fail)
    assert "not available" in ok(api.get("/notes"), 503)["detail"]


def test_saved_notes_remember_their_subject(api):
    subject = ok(api.post("/subjects", json={"name": "Graphs"}), 201)["id"]
    note = {"title": "Nodes", "content": "Text"}
    assert ok(api.post("/notes", json=note), 201)["subject_id"] is None
    saved = ok(api.post("/notes", json={**note, "subject_id": subject}), 201)
    assert saved["subject_id"] == subject
    ok(api.post("/notes", json={**note, "subject_id": subject + 1000}), 404)
    assert [n["subject_id"] for n in ok(api.get("/notes"))] == [subject, None]
    assert api.delete(f"/subjects/{subject}").status_code == 204
    assert [n["subject_id"] for n in ok(api.get("/notes"))] == [None, None]     # kept
