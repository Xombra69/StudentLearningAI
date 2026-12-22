from agents import notes_agent

notes_agent.ask_llm = lambda prompt, timeout=30: "NOTES"
notes_agent.get_material = lambda sources, topic: "word " * 26000  # 130,000 characters

parts = notes_agent.split_text(notes_agent.get_material([], ""))
print("Parts:", len(parts))
print("All parts within limit:", all(len(p) <= notes_agent.PART_SIZE for p in parts))
text, truncated = notes_agent.generate_notes(["x"])
print("Truncated:", truncated)
print("Notes blocks:", text.count("NOTES"))