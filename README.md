# Study Assistant

A study website for a college. Students keep their notes in one place, and an AI helps them study
from those notes. Faculty enter marks and set class quizzes. Administrators manage people and courses.

Live at https://student-learning-ai-zfg7.vercel.app. Accounts are made by an administrator, and only
for people aged 18 or over.

## What each person can do

| Role | Can |
|---|---|
| Student | Add study files, ask questions about them, get notes and practice quizzes, take class quizzes, and see what is due, attendance, progress and published marks |
| Faculty | Mark attendance, enter and publish marks, set assignments, write class quizzes or have the AI draft them, see who may need support, and see practice results that students share |
| Administrator | Add people, courses and exams, switch accounts off, and see totals and a log of changes |

Nobody else can read a student's files, notes, chats or practice quizzes on the website, including
faculty and administrators. A student can choose to share a subject with a course: its faculty then see
practice results by topic and the number of quizzes in the last 7 days, but no questions, answers, notes or files.

## How it fits together

```text
Browser: Next.js on Vercel
  |-- signs in with ----> Firebase
  '-- asks ------------> FastAPI on Render --> Supabase (records and private files)
                                          |--> Gemini (AI)
                                          '--> Firebase (messages to phones and computers)
```

The database itself decides who may see which record, so a mistake in the website cannot show one
student's records to another.

## Run it on your computer (Windows)

You need [Python 3.12](https://www.python.org/downloads/), [Node.js](https://nodejs.org/) 24 or newer
and Git. The database, sign-in and AI are online services: set them up first with parts 1 to 3 of
[DEPLOYMENT.md](DEPLOYMENT.md). If this computer already has `backend/.env` and
`backend/firebase-admin.json`, that is done.

In one terminal, start the backend:

```
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --reload
```

In a second terminal, start the website:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The two install commands are needed only the first time, and again after
the packages change.

**Careful:** the local website uses whatever database is in `backend/.env`. If that is the live one,
changes made here are real.

## Check it

```
cd backend
.venv\Scripts\python -m pytest
.venv\Scripts\python -m pytest tests_db
cd ..\frontend
npm run lint
npm run build
```

The tests make their own small database. They never touch Supabase, Firebase or Gemini.

## Where things are

| Place | What it is |
|---|---|
| [DEPLOYMENT.md](DEPLOYMENT.md) | Putting it online, updating it, and what to do when something breaks |
| [backend/README.md](backend/README.md) | How the backend works, backups and reminders |
| [frontend/README.md](frontend/README.md) | How the website is organised |
| [TEST_REPORT.md](TEST_REPORT.md) | What was tested, the security review, and how many students it can serve |
| [MIGRATION_PLAN.md](MIGRATION_PLAN.md) | The plan and decisions behind the move from Streamlit |
| `app.py`, `ui`, `agents`, `services` and the other folders here | The first version, made with Streamlit. No longer used |
