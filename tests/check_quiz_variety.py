import re

from agents import quiz_agent
from rag import retriever

RUNS = 3


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def same(a, b):
    wa, wb = words(a), words(b)
    return len(wa & wb) / max(1, len(wa | wb)) >= 0.6


topic = input("Topic to test (use the one that repeats): ").strip()
if not retriever.INDEX_PATH.exists():
    retriever.build_index()

found = retriever.search(topic, top_k=30)
best = found[0]["score"]
close = [p for p in found if p["score"] >= best - 0.10]

print("\n--- PART 1: your notes ---")
print("Best match score:", round(best, 2))
print("Passages close to the best match:", len(close),
      "(the quiz generator reads only the top 6)")
print("Words in the 6 passages it reads:", sum(len(p["text"].split()) for p in found[:6]))
print("Files:", sorted({p["source"] for p in found[:6]}))

print("\n--- PART 2: three quizzes on the same topic ---")
runs = []
for number in range(1, RUNS + 1):
    print(f"Writing quiz {number}...", flush=True)
    try:
        runs.append([q["question"] for q in quiz_agent.generate_quiz(topic, 5)])
    except Exception as error:
        print("Failed:", str(error)[:150])
        runs.append([])

for number, questions in enumerate(runs, start=1):
    print(f"\nQuiz {number}:")
    for question in questions:
        print(" -", question)

print("\n--- RESULT ---")
for number in range(1, len(runs)):
    earlier = [q for run in runs[:number] for q in run]
    repeats = sum(any(same(q, e) for e in earlier) for q in runs[number])
    print(f"Quiz {number + 1}: {repeats} of {len(runs[number])} questions repeat earlier quizzes")