import tempfile
from pathlib import Path

from database import db

# Use a temporary database so test data never enters the real one
with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()

    student_id = db.add_student("Test Student", "BSc CS (AI & ML)")
    print("Student:", db.get_student(student_id)["name"])

    db.add_quiz_result(student_id, "Python", 3, 5,
                       [("What is len([1, 2])?", "1", "2")])
    db.add_quiz_result(student_id, "Python", 4, 5)

    result = db.get_topic_performance(student_id)[0]
    print("Attempts:", result["attempts"])
    print("Score:", result["correct"], "/", result["total"])

db.DB_PATH = Path("data") / "student_learning.db"
db.init_db()
print("Real database created")