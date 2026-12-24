import tempfile
from pathlib import Path

from streamlit.testing.v1 import AppTest

from agents import retrieval_agent
from database import db

prompts, passages_used = [], []
retrieval_agent.retriever.INDEX_PATH = Path(__file__)       # pretend the index exists


def fake_search(question, top_k=3):
    passages_used.append(top_k)
    return [{"text": f"passage {i}", "source": "notes.docx", "score": 0.9} for i in range(top_k)]


def fake_ai(prompt, timeout=30):
    prompts.append((prompt, timeout))
    return "An answer."


retrieval_agent.retriever.search = fake_search
retrieval_agent.ask_llm = fake_ai

print("--- Answer styles ---")
retrieval_agent.answer("What is RDF?", detailed=True)
retrieval_agent.answer("What is RDF?", detailed=False)
print("Passages read (detailed, brief):", passages_used)
print("Detailed asks for depth:", "250 to 400 words" in prompts[0][0])
print("Brief asks for a short answer:", "two to four sentences" in prompts[1][0])
print("Default is detailed:", (retrieval_agent.answer("x") and "250 to 400 words" in prompts[2][0]))
print("Time allowed (seconds):", prompts[0][1])

print("--- Chat page ---")
asked = []
retrieval_agent.answer = lambda question, detailed=True: (
    asked.append(detailed) or {"answer": "Reply.", "sources": []})


def page():
    from ui import chat_view
    chat_view.show()


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    app = AppTest.from_function(page, default_timeout=30)
    app.session_state["student_id"] = sid
    app.run()
    print("Errors on open:", len(app.exception))
    app.chat_input[0].set_value("What is RDF?").run()
    print("Default style sent:", asked)
    app.segmented_control[0].set_value("Brief").run()
    app.chat_input[0].set_value("What is OWL?").run()
    print("After choosing Brief:", asked)
    print("Errors at end:", len(app.exception))