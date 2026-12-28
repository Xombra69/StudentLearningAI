"""The app's clock: always India time, whatever time zone the computer or server uses."""
from datetime import datetime, timedelta, timezone

INDIA = timezone(timedelta(hours=5, minutes=30))      # India has no daylight saving


def now():
    """Current India time, without a zone, like the times saved in the database."""
    return datetime.now(INDIA).replace(tzinfo=None)


def today():
    return now().date()
