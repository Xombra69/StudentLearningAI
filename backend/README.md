# Backend (FastAPI)

The Python API for the new website. **It runs only on your own computer for now**, with a
copy of the data. There is no real sign-in until step 6 of the migration, so it refuses to
start on a server.

## Set up once

From the `backend` folder:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env
.venv\Scripts\python scripts\copy_data.py
```

`copy_data.py` only reads the Streamlit app's data. Add `--replace` to throw away the test
copy and start again from the real data.

## Run

```
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Open http://localhost:8000/docs, click **Authorize** and enter a student ID such as `1`.
Press `Ctrl+C` in the terminal to stop.

## Test

```
.venv\Scripts\python -m pytest
```

Tests use their own empty database and never call Gemini.

## Folders

| Folder | Purpose |
|---|---|
| `app/api` | Web requests. Finds the student's own records and calls the rules |
| `app/services`, `app/agents`, `app/coordinator` | The rules and agents, copied from the Streamlit app |
| `app/rag` | Library files and search |
| `app/database` | Tables and queries |
| `app/core` | Who is asking, and safe errors |
| `app/schemas.py` | What requests must contain and what answers look like |

## Working now

Health, profile, today's numbers and reminders, subjects, exam plans, tasks, schedule,
sessions and progress.

## Not built yet

Next activity, topic suggestions, library, notes, chat, quizzes and deleting a subject
(step 4b); PostgreSQL (step 5); real sign-in (step 6).
