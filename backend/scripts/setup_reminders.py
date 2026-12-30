"""Make the Supabase database look for reminders every five minutes, also while the free server
sleeps. It wakes the server only when a message is waiting to be sent.

    .venv\\Scripts\\python scripts\\setup_reminders.py https://address-of-the-api
    .venv\\Scripts\\python scripts\\setup_reminders.py off

Uses DATABASE_URL, the administrator login. Safe to run again."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import postgres  # noqa: E402

JOBS = {
    "study-reminders": ("*/5 * * * *", "SELECT app.make_reminders()"),
    # One minute later. A sleeping server needs about a minute to answer
    "wake-server": ("1-59/5 * * * *",
                    "SELECT net.http_get(url := '{url}/health', timeout_milliseconds := 60000) "
                    "WHERE EXISTS (SELECT 1 FROM app.waiting_pushes)"),
    "tidy-schedule-history": ("17 20 * * *", "DELETE FROM cron.job_run_details "
                                             "WHERE end_time < now() - interval '3 days'")}


def main():
    if len(sys.argv) != 2 or not (sys.argv[1] == "off" or sys.argv[1].startswith("https://")):
        sys.exit(__doc__)
    url = sys.argv[1].rstrip("/")
    if "'" in url:
        sys.exit("That is not an address.")
    with postgres.connect("DATABASE_URL") as conn:
        if url != "off":
            conn.execute("CREATE EXTENSION IF NOT EXISTS pg_cron")
            conn.execute("CREATE EXTENSION IF NOT EXISTS pg_net")
        elif not conn.execute("SELECT 1 FROM pg_extension WHERE extname = 'pg_cron'").fetchone():
            sys.exit("Nothing is scheduled.")
        for name, (when, command) in JOBS.items():
            if url == "off":
                conn.execute("SELECT cron.unschedule(jobid) FROM cron.job WHERE jobname = %s", (name,))
            else:
                conn.execute("SELECT cron.schedule(%s, %s, %s)",
                             (name, when, command.replace("{url}", url)))
        for job in conn.execute("SELECT jobname, schedule, active FROM cron.job ORDER BY jobid"):
            print(job["jobname"], job["schedule"], "on" if job["active"] else "off")


if __name__ == "__main__":
    main()
