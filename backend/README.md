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

## Slow work

Notes, chat, quizzes, topic suggestions, schedules, uploads and the next activity run in the
background. The request returns a job. Ask `GET /jobs/{id}` until its status is `finished` or
`failed`. Each student can have one job at a time and 40 AI jobs a day.

## Gemini

Everything except AI writing works without a key. To use AI, open `backend/.env` in VS Code and
add your own `GEMINI_API_KEY=` line, then restart the API. See what it used with:

```
.venv\Scripts\python scripts\ai_usage.py
```

## Working now

Everything the Streamlit app does except creating profiles, which will become accounts made by
an administrator: today, next activity, subjects, exam plans, planner, library, notes with
highlights, chat, quizzes and progress.

## Not built yet

PostgreSQL (step 5), real sign-in (step 6), and faculty and administrator features (step 7).

## Memory

Measured on Windows with the real search model: 129 MB at start, about 300 MB in use, 410 MB at
its highest while indexing an 80,000 word file. A 512 MB server is possible but tight. It must
be measured again on the server itself.
