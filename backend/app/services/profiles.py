from app.coordinator import coordinator

AVATARS = ("fox", "panda", "rocket", "moon", "owl")
MIN_LIMIT, MAX_LIMIT = 25, 240      # minutes of study per day


def avatar_of(student):
    return student.get("avatar") if student.get("avatar") in AVATARS else AVATARS[0]


def daily_limit(student):
    return student.get("daily_limit") or coordinator.DEFAULT_LIMIT


def allowed_limit(student):
    """The daily limit, kept inside the range a student may choose."""
    return min(MAX_LIMIT, max(MIN_LIMIT, daily_limit(student)))
