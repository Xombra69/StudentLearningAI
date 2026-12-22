import json
import re
import tempfile
from pathlib import Path

from agents import quiz_agent
from database import db

script = []      # each entry: list of question texts the fake AI returns
prompts = []


def fake_search(topic, top_k=3):
    return [{"text": f"PASSAGE-{i}", "score": 0.80 - i * 0.002} for i in range(30)]


def fake_ai(prompt, timeout=30):
    prompts.append(prompt)
    texts = script.pop(0)
    return json.dumps([{"question": t, "options": ["A", "B", "C", "D"],
                        "answer": "A", "explanation": "Because."} for t in texts])


quiz_agent.retriever.INDEX_PATH = Path(__file__)       # pretend the index exists
quiz_agent.retriever.search = fake_search
quiz_agent.ask_llm = fake_ai


def unique(start, n):
    return [f"Unique question number {start + i} zeta{start + i}" for i in range(n)]


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")

    print("--- Quiz sizes ---")
    for count in (5, 10, 15):
        script.append(unique(count * 100, count + 2))
        quiz = quiz_agent.generate_quiz("topic", count, sid)
        sent = len(re.findall(r"PASSAGE-", prompts[-1]))
        print(f"Asked for {count}: got {len(quiz)}, passages sent {sent}")

    print("--- Repeats are removed ---")
    db.add_asked_questions(sid, "graphs", ["What is a node?"])
    script.append(["What is a node in a graph?"] + unique(900, 6))
    quiz = quiz_agent.generate_quiz("graphs", 5, sid)
    texts = [q["question"] for q in quiz]
    print("Got:", len(quiz), "| repeat removed:", "What is a node in a graph?" not in texts)
    print("Earlier question shown to the AI:", "- What is a node?" in prompts[-1])

    print("--- Retry when too few ---")
    script.append(unique(2000, 3))
    script.append(unique(3000, 4))
    calls_before = len(prompts)
    quiz = quiz_agent.generate_quiz("retry topic", 5, sid)
    print("Got:", len(quiz), "| AI calls used:", len(prompts) - calls_before)

    print("--- Not covered by the notes ---")
    script.append([])
    print("Got:", len(quiz_agent.generate_quiz("unknown", 5, sid)), "| left in script:", len(script))

    print("--- History is saved ---")
    print("Remembered for 'graphs':", len(db.get_asked_questions(sid, "graphs")))