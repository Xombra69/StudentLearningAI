from fastapi import APIRouter

from app.core.errors import NotFound
from app.core.identity import Student
from app.database import db
from app.schemas import Progress, RecordId
from app.services import planner, progress

router = APIRouter(tags=["Progress"])


@router.get("/progress", response_model=Progress)
def read_progress(student: Student, subject_id: RecordId | None = None):
    """Scores by topic, weakest first, and how much of the study plan is done."""
    if subject_id is not None and not db.get_subject(student["id"], subject_id):
        raise NotFound("Subject")
    with db.transaction():
        info = progress.overview(student["id"], subject_id)
        plan = progress.study_plan(student["id"], subject_id)
    analysis = info["analysis"]
    return {"average": info["average"], "questions_asked": analysis["questions_asked"],
            "topics": [{**t, "attempts": info["attempts"][t["topic"]]}
                       for t in analysis["topics"]],
            "recurring": analysis["recurring"], "revise": analysis["revise"],
            "sessions_total": plan["sessions"], "sessions_done": plan["sessions_done"],
            "plan": [{**t, "due": planner.due_status(t["deadline"]), "sessions": [
                {**s, "study_topic": planner.study_topic(s)} for s in t["sessions"]]}
                for t in plan["tasks"]]}
