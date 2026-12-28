from app.agents import notes_agent


def test_long_material_is_split_and_limited(monkeypatch):
    material = "word " * 26000      # 130,000 characters
    monkeypatch.setattr(notes_agent, "ask_llm", lambda prompt, timeout=30: "NOTES")
    monkeypatch.setattr(notes_agent, "get_material",
                        lambda student_id, sources, topic="", subject_id=None: material)
    parts = notes_agent.split_text(material)
    assert len(parts) == 5
    assert all(len(p) <= notes_agent.PART_SIZE for p in parts)
    text, truncated = notes_agent.generate_notes(1, ["x"])
    assert truncated
    assert text.count("NOTES") == 4
