from agents import retrieval_agent


def page():
    from ui import chat_view
    chat_view.show()


def test_detailed_and_brief_answers(monkeypatch):
    prompts, passages = [], []

    def search(student_id, question, top_k=3, subject_id=None):
        passages.append(top_k)
        return [{"text": f"passage {i}", "source": "notes.docx", "score": 0.9}
                for i in range(top_k)]

    monkeypatch.setattr(retrieval_agent.retriever, "search", search)
    monkeypatch.setattr(retrieval_agent, "ask_llm", lambda prompt, timeout=30: (
        prompts.append((prompt, timeout)) or "An answer."))

    assert retrieval_agent.answer(1, "What is RDF?", detailed=True)["answer"] == "An answer."
    retrieval_agent.answer(1, "What is RDF?", detailed=False)
    retrieval_agent.answer(1, "x")
    assert passages[:2] == [8, 4]
    assert "250 to 400 words" in prompts[0][0]
    assert "two to four sentences" in prompts[1][0]
    assert "250 to 400 words" in prompts[2][0]      # detailed is the default
    assert prompts[0][1] == 60


def test_chat_page_sends_the_chosen_style(open_page, monkeypatch):
    asked = []
    monkeypatch.setattr(
        retrieval_agent, "answer",
        lambda student_id, question, detailed=True, subject_id=None: (
            asked.append(detailed) or {"answer": "Reply.", "sources": []}))
    app = open_page(page)
    app.chat_input[0].set_value("What is RDF?").run()
    app.segmented_control[0].set_value("Brief").run()
    app.chat_input[0].set_value("What is OWL?").run()
    assert asked == [True, False]
    assert not app.exception
