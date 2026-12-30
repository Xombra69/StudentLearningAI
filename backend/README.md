# Backend (FastAPI)

The Python API for the new website. It is not online yet, and uses a copy of the data in a
Supabase test project.

## Set up once

From the `backend` folder:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env
```

Open `backend/.env` in VS Code and set `DATABASE_URL` to the Session pooler address of a
**test** Supabase project. Then:

```
.venv\Scripts\python scripts\setup_database.py
.venv\Scripts\python scripts\move_data.py
```

The first command creates the tables, and a restricted login for the API, which it saves as
`APP_DATABASE_URL`. Only that login will go on the server. `DATABASE_URL` can change everything,
so it stays on this computer.

The second copies the Streamlit app's data, which is only read. It shows old and new numbers side
by side, saves nothing if anything differs, and prints the student IDs to use. Add `--replace` to
throw away the test copy and start again from the real data.

Uploaded files stay in `backend/data/files` until you add the project's secret key to
`backend/.env` as `SUPABASE_SECRET_KEY`. Then create the private bucket and move the files:

```
.venv\Scripts\python scripts\setup_storage.py
.venv\Scripts\python scripts\move_data.py --replace
```

## Sign-in

Firebase keeps emails and passwords. Our database keeps roles, and is asked on every request, so
switching an account off works at once. There is no open sign-up: administrators add people.

Save the Firebase administrator key as `backend/firebase-admin.json`. Git ignores it. Then create
the first administrator, and give a moved profile its owner's email address:

```
.venv\Scripts\python scripts\accounts.py admin
.venv\Scripts\python scripts\accounts.py student 137
```

Each person needs a different email address. Firebase emails a link for choosing a password.
After this, `move_data.py --replace` refuses to throw away the test copy.

On this computer only, `X-Test-Student` can still be used in place of signing in.

## Run

```
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Open http://localhost:8000/docs, click **Authorize** and enter a student ID that
`move_data.py` printed.
Press `Ctrl+C` in the terminal to stop.

## Put it online

`render.yaml` in the main folder tells Render how to run the API on its free plan. Render asks for
four secrets: `APP_DATABASE_URL`, `SUPABASE_SECRET_KEY` and `GEMINI_API_KEY` from `backend/.env`,
and `FIREBASE_ADMIN_JSON`, which is everything inside `firebase-admin.json`. Never give it
`DATABASE_URL`: the API refuses to start with it there.

The free server sleeps after 15 minutes without visitors and takes about a minute to wake. It
forgets files on its own disk when it restarts, so an upload it was still reading must be repeated.

## Test

```
.venv\Scripts\python -m pytest
```

Tests use a small PostgreSQL on this computer, which the first run prepares in about half a
minute. They never touch Supabase or your data, and never call Gemini or Firebase.

The database's security rules have their own checks. Add `--supabase` to run them on the real test
project, which takes about two minutes and saves nothing there:

```
.venv\Scripts\python -m pytest tests_db
```

## Folders

| Folder | Purpose |
|---|---|
| `app/api` | Web requests. Finds the student's own records and calls the rules |
| `app/services`, `app/agents`, `app/coordinator` | The rules and agents, copied from the Streamlit app |
| `app/rag` | Library files and search |
| `app/database` | Queries and connections |
| `app/firebase.py` | Checks sign-ins, and creates and switches off Firebase accounts |
| `app/storage.py` | Where uploaded files are kept: a private Supabase bucket, or `backend/data/files` without a key |
| `migrations` | Tables and security rules. Never edit one that has already run. Add a new one |
| `app/core` | Who is asking, and safe errors |
| `app/schemas.py` | What requests must contain and what answers look like |

## Slow work

Notes, chat, quizzes, class quiz drafts, topic suggestions, schedules, uploads and the next activity run in the
background. The request returns a job. Ask `GET /jobs/{id}` until its status is `finished` or
`failed`. Each person can have one job at a time and 40 AI jobs a day.

## Gemini

Everything except AI writing works without a key. To use AI, open `backend/.env` in VS Code and
add your own `GEMINI_API_KEY=` line, then restart the API. See what it used with:

```
.venv\Scripts\python scripts\ai_usage.py
```

## Working now

Sign-in with three roles, and administrators adding people and switching accounts off.

Everything the Streamlit app does except creating profiles, which are now accounts made by an
administrator: today, next activity, subjects, exam plans, planner, library, notes with
highlights, chat, quizzes and progress.

## Backups

Supabase's free plan makes no backups, so save one yourself, for example every week:

```
.venv\Scripts\python scripts\backup.py save
```

It goes to `data/backups`, which Git ignores. It holds everybody's personal records, so keep it
private, copy it somewhere safe and delete old ones. To check that a backup works, restore it into
a temporary database on this computer:

```
.venv\Scripts\python scripts\backup.py practise data\backups\NAME.zip
```

After losing everything: make a new Supabase project, put its addresses and key in `.env`, then run
`scripts\setup_database.py` (it makes the tables), `scripts\setup_storage.py` and
`scripts\backup.py restore`, and `scripts\setup_reminders.py` last. Passwords are kept by Firebase.

## Push messages

A thread beside the API sends new notifications to students who turned messages on, through
Firebase. Reminders that depend on the time (a study session, or what is due tomorrow) are made by
the database itself. On Supabase, turn that on once, after `alembic upgrade head`:

```
.venv\Scripts\python scripts\setup_reminders.py https://address-of-the-api
```

It runs every five minutes, also while the free server sleeps, and wakes the server only when a
message is waiting. The same command with `off` stops it.

## Memory

Measured on Windows with the real search model, before the move to PostgreSQL: 129 MB at start, about 300 MB in use, 410 MB at
its highest while indexing an 80,000 word file. 
On Render's free plan (2026-12-28), files of 5,000, 20,000 and 80,000 words took 38 seconds, 2.5
minutes and 10 minutes. The server never restarted and kept answering. A quiz or chat answer took
about 5 seconds. Files are read by one worker and all other jobs
by another, so a long file only delays other uploads.
