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

## PostgreSQL (being prepared)

The API still uses SQLite. The PostgreSQL tables and their security rules are ready in
`migrations/`. `backend/.env` needs `DATABASE_URL`, the Session pooler address of a **test**
Supabase project. Then create or update the tables with:

```
.venv\Scripts\python scripts\setup_database.py
```

This also creates a restricted login for the API and saves it as `APP_DATABASE_URL`. Only that
one will go on the server. `DATABASE_URL` can change everything, so it stays on this computer.

Check the security rules (about a minute, and nothing is saved in the database):

```
.venv\Scripts\python -m pytest tests_db
```

Rehearse moving the Streamlit data. The original is only read. The script shows old and new
numbers side by side, and saves nothing if anything differs. Uploaded files are not sent yet,
only their names, text and search vectors:

```
.venv\Scripts\python scripts\move_data.py --replace
```

Never edit a migration that has already run. Add a new one.

## Not built yet

Switching the API to PostgreSQL and private file storage, real sign-in (step 6), and faculty and administrator features (step 7).

## Memory

Measured on Windows with the real search model: 129 MB at start, about 300 MB in use, 410 MB at
its highest while indexing an 80,000 word file. A 512 MB server is possible but tight. It must
be measured again on the server itself.
