# Migration Audit: Student Learning Assistant

Phase 1 of the move from Streamlit to Next.js + FastAPI. Audited 2026-12-28 at commit `1d515d0`.
No application code was changed. The database was inspected, and the tests were run, on scratch copies.

## Summary

- The app is a working **single-student study assistant**. It is not yet an academic management platform: it has no login, faculty, administrators, institutions, marks entry, assignments or stored notifications. Those are new features, not migrations.
- The code is in good shape to migrate. **Only `app.py` and `ui/` import Streamlit.** The agents, coordinator, database and search code can already be called as plain Python.
- The main work is **identity and ownership** (any user can open any profile), **storage** (SQLite and local files) and **everything for faculty and administrators**.
- One existing bug loses data and should be fixed early: a failed replan deletes the student's old plan (section 5.2, B1).
- Section 9 lists the decisions needed before Phase 3.

## 1. Existing architecture

```text
Browser -> Streamlit (app.py) -> ui/*_view.py
                                   |-> coordinator/coordinator.py -> agents/*
                                   |-> agents/* (most pages call agents directly)
                                   |-> rag/library.py  (files)
                                   '-> database/db.py  (SQLite)
agents/* -> rag/retriever.py -> data/indexes/<student>.npz   (local embeddings)
         -> utils/llm_client.py -> Google Gemini API
```

Entry point: `app.py`, started with `streamlit run app.py`. At each run it creates or upgrades the database, runs a legacy file migration, selects the **first student in the database** and shows nine pages.

### 1.1 Files

| File | Purpose |
|---|---|
| `app.py` | Page setup, CSS, navigation, startup migrations |
| `config.py` | Database path, `.env` loading, Gemini settings |
| `utils/llm_client.py` | `ask_llm()`: main Gemini model, then a backup model |
| `database/schema.sql`, `database/db.py` | Tables, column upgrades and all SQL |
| `rag/ingest.py` | Reads PDF, DOCX, TXT and MD files |
| `rag/library.py` | Add, move and remove files; delete a subject; legacy migration |
| `rag/retriever.py` | Splits text, builds embeddings, cosine search |
| `coordinator/coordinator.py` | Picks a subject and next activity, then runs an agent |
| `agents/*.py` | Eight modules, see 1.2 |
| `ui/*_view.py` | Ten Streamlit views |
| `tests/test_*.py` | 24 test scripts |
| `scripts/generate_docs.py` | **Empty file** |
| `project_code.txt` | Old text dump of the code, ignored by Git, not used |
| `docs/` | Empty folder |

The `__init__.py` files are all empty.

### 1.2 Agents

| Module | Responsibility | Uses Gemini | Uses search |
|---|---|---|---|
| `performance_agent` | Topic scores, Weak/Developing/Strong, recurring mistakes, topic mastery, subject summary | No | No |
| `recommendation_agent` | Next action: Practice, Revision, Explanation or Progression | No | Yes |
| `time_agent` | 25-minute session scheduling, daily limit, breaks, reminders | No (through `topic_planner`) | No |
| `subject_planner` | Topic list from notes, plan up to the exam date | Yes | Yes |
| `topic_planner` | Splits a task into session topics, with a non-AI fallback | Yes | Yes |
| `quiz_agent` | Creates, validates, de-duplicates and scores quizzes | Yes | Yes |
| `notes_agent` | Study notes from the library | Yes | Yes |
| `retrieval_agent` | Answers questions from the library only | Yes | Yes |

**How they communicate:** direct, synchronous function calls that pass dictionaries, with the database as shared state. There is no queue, event bus or agent framework.

The coordinator uses five of the eight: performance, recommendation, time, quiz and retrieval. Its choices are fixed rules, not AI. It considers the nearest exam first, then the least mastered subject.

### 1.3 Mapping to the intended agents

| Intended agent | Today | Status |
|---|---|---|
| Academic Performance Analysis | `performance_agent` | Exists |
| Adaptive Study Planning | `time_agent`, `subject_planner`, `topic_planner` | Exists |
| Assessment Management | `quiz_agent` | Partial: AI practice quizzes only, none created by faculty |
| Central Coordinator | `coordinator` | Exists, for one student's next activity |
| Academic Intervention | `recommendation_agent` | Partial: advises the student, never alerts faculty |
| Study Engagement Monitoring | `time_agent.reminders`, `minutes_today` | Partial: no engagement history or score |
| Institutional Analytics | None | **Missing** |

`notes_agent` and `retrieval_agent` are not in the intended list but are core working features. Keep them.

## 2. Existing features

| Feature | UI | Logic |
|---|---|---|
| Profiles, avatar, daily limit | `profile_view` | `db` |
| Next activity, with an explanation of the decision | `today_view` | `coordinator` |
| Subject dashboard, mastery, exam date, exam plan | `subjects_view` | `performance_agent`, `subject_planner` |
| Upload, paste, move and remove material | `library_view` | `rag/library` |
| Generate, highlight, save and download notes | `notes_view` | `notes_agent` |
| Chat with own notes, brief or detailed | `chat_view` | `retrieval_agent` |
| Quizzes of 5, 10 or 15 questions, review, history | `quiz_view` | `quiz_agent` |
| Scores by topic, study plan progress, next step | `progress_view` | `performance_agent`, `recommendation_agent` |
| Tasks, deadlines, timetable, missed sessions | `planner_view` | `time_agent` |
| Study session with notes and a quiz | `session_view` | `notes_agent`, `quiz_agent` |
| Sidebar reminders, refreshed every 60 seconds | `planner_view` | `time_agent.reminders` |

Behaviour that is easy to lose in a rewrite:

- **Unsaved quizzes and draft notes exist only in the Streamlit session.** Refreshing loses them.
- **Note highlights are stored in browser `localStorage`** under a key made from the note's text. They do not follow the student to another device, and they will not carry over to a new domain.
- Study sessions are marked done by hand. There is no timer.
- Links between pages prefill the topic and subject and can start generation automatically.

**Requested but not present at all:** sign-in, roles, faculty and admin interfaces, institutions, courses and enrolment, physical and practical marks, assignments, faculty-made assessments, announcements, push notifications and notification history.

## 3. Existing database

SQLite at `data/student_learning.db`. Integrity and foreign key checks pass, and there are no orphaned subject links.

| Table | Rows | Purpose |
|---|---|---|
| `students` | 2 | Name, course, avatar, daily limit |
| `subjects` | 2 | Belongs to **one student**; name and exam date |
| `tasks` | 8 | Title, deadline, minutes, status, topics (JSON), source, start date |
| `study_schedules` | 14 | Sessions; all are done |
| `quiz_results` | 6 | Topic, score, total, subject |
| `incorrect_answers` | 18 | Question, given answer, correct answer |
| `asked_questions` | 5 | Earlier questions, used to prevent repeats |
| `interactions` | 16 | Chat messages |
| `topic_performance` | 4 | Running totals; written but **read only by a test** |
| `analysis_results` | 2 | Latest analysis (JSON); written but **never read** |
| `saved_notes` | 0 | Notes |

Outside the database: three DOCX files in `data/libraries/1/1/`, one search index (181 passages, 384 numbers each) and a backup of the same three documents in `data/knowledge_base_backup/`.

Points for the PostgreSQL design:

- `tasks.subject_id` and `quiz_results.subject_id` have no foreign key.
- Dates are text. `taken_at` and `created_at` are **UTC**, while `start_time` is **local time with no zone**. The migration needs an agreed time zone.
- Only correct totals and wrong answers are stored. Full quizzes, options and explanations are not, so past quizzes cannot be rebuilt.
- There are no indexes on `student_id` columns.
- `topic_performance` can be recalculated from `quiz_results`, so it need not be migrated as a separate copy.

## 4. Dependencies and services

Python 3.12.10. Only Streamlit is pinned in `requirements.txt`. `numpy` is imported but not listed.

| Package | Installed | In new backend |
|---|---|---|
| streamlit | 1.68.0 | No, legacy only |
| google-genai | 3.12.0 | Yes |
| fastembed / onnxruntime | 0.10.0 / 1.32.0 | Yes |
| numpy | 2.5.5 | Yes |
| pypdf / python-docx | 7.4.2 / 1.2.0 | Yes |
| python-dotenv | 1.2.4 | Yes |
| Markdown | 3.11.4 | No, the frontend will render Markdown |

- **External API:** Google Gemini. `.env` selects `gemini-3.5-flash-lite`; the backup in code is `gemini-3.8-flash`. Google lists both as stable.
- **Embedding model:** `BAAI/bge-small-en-v1.5`, run locally. It is downloaded on first use to the temporary folder.
- **Environment variables:** `GEMINI_API_KEY`, `GEMINI_MODEL`.
- **Node.js:** v26.15.1 is installed in `C:\Program Files\nodejs`, but was not on the PATH of the terminal used for this audit.
- **Git:** remote is on GitHub. `.env`, `data/` and databases are ignored and were not found in the history. No Google-style API key was found in the history.

## 5. Problems

### 5.1 What prevents deployment

| # | Problem | Location |
|---|---|---|
| D1 | No authentication. "Switch profile" opens any student's data | `ui/profile_view.py:109` |
| D2 | Several database functions take only a record ID and do not check the owner, for example `delete_note`, `complete_session`, `complete_task`, `rename_subject`. As APIs, these would let one student change another's data | `database/db.py` |
| D3 | Data is in local files, which most hosts erase on redeploy | `config.py:7`, `rag/ingest.py:7`, `rag/retriever.py:10` |
| D4 | AI work blocks the request. Allowing for the backup model, the configured timeouts add up to 12 minutes for notes and 6 for a 15-question quiz. Typical times should be far shorter | `agents/notes_agent.py:59`, `agents/quiz_agent.py:55` |
| D5 | Quiz answers are held in the page's session. An API must keep them on the server until submission | `ui/quiz_view.py:79` |
| D6 | Every file change re-embeds the student's **whole** library, with no locking | `rag/retriever.py:37` |
| D7 | No limit on AI use per user, and no app-level limit on upload count or total storage | `utils/llm_client.py`, `rag/library.py:31` |
| D8 | `datetime.now()` uses the server's clock. A server in UTC would plan at the wrong local time | agents, `ui/` |
| D9 | Errors are shown to users as raw exception text, and logging uses `print` | `ui/`, `utils/llm_client.py` |

### 5.2 Existing bugs

B1 to B3 were reproduced on scratch copies.

| # | Bug | Effect |
|---|---|---|
| **B1** | `create_plan` deletes the old plan **before** checking the new one (`agents/subject_planner.py:79`) | Replanning with an exam under 3 days away shows an error **and erases the existing plan**. In the test, 3 tasks became 0 |
| B2 | `minutes_today` uses the *scheduled* date, not the completion date (`agents/time_agent.py:13`) | Finishing a future session today counts as 0 minutes today. There is no completion time in the database |
| B3 | `topic_performance` treats "P" and "p" as different topics; the analysis treats them as one | Totals disagree. No visible effect, because the table is unused |
| B4 | With under 10 minutes free, Practice changes to Revision even if there are no mistakes to review (`coordinator/coordinator.py:45`, `:86`) | The AI can be asked to "Explain:" nothing. Found by reading the code |

### 5.3 Tests

All 24 scripts ran without crashing, in 22 seconds. However, **they contain no `assert` statements**. They print results for a person to read, so a wrong answer would still pass. I read the output and saw nothing unexpected. Before refactoring, the important ones should become real pytest tests.

`tests/test_db.py` also opens the **real** database at the end. It only creates missing tables, but tests should not touch it.

The main app also started without errors on a copy of the real database. Live Gemini calls were **not** tested.

## 6. Reusable without changing the logic

- Scoring, levels, mastery and summaries in `performance_agent`
- Recommendation rules
- Scheduling algorithm (`build_schedule`, `next_free`) and `plan_specs`
- Quiz validation, repeat detection and scoring
- All Gemini prompts
- Text extraction and splitting
- Coordinator decision rules

They still need import path changes, and `db` calls will point to a new data layer.

## 7. Needs refactoring

| Area | Change |
|---|---|
| `database/db.py` | PostgreSQL, with every query limited to the signed-in user and institution |
| `rag/library.py` | Files in private Supabase Storage; validate names, types and sizes |
| `rag/retriever.py` | Vectors in PostgreSQL (`pgvector`, 384 dimensions); index only the changed file |
| `quiz_agent` | Store the generated quiz on the server; never send answers before submission |
| `notes_agent`, `subject_planner`, `quiz_agent` | Run as background jobs with progress |
| `subject_planner.create_plan` | Validate first, then replace the plan in one transaction (fixes B1) |
| `time_agent` | Accept the user's time zone; record completion time (fixes B2) |
| `llm_client` | Proper logging, usage limits, safe error messages |
| `ui/*` | Rebuild in React. Move the logic now inside views, such as today's statistics, session states and duplicate-name checks, into services |

## 8. Proposed architecture

```text
Next.js on Vercel --(Firebase ID token)--> FastAPI container --> Supabase PostgreSQL + pgvector
       |                                      |   |--> Supabase Storage (private files)
       '--> Firebase Auth (sign-in)           |   |--> Gemini API
                                              |   '--> Firebase Cloud Messaging
                                              '--> worker process (jobs, reminders)
```

The browser talks to Firebase for sign-in and to FastAPI for everything else. It **never** accesses Supabase directly.

### 8.1 Where FastAPI should run

**Recommendation: a separate container host, such as Render.** Vercel is possible, but a poorer fit.

| Need | Vercel Python Functions | Container |
|---|---|---|
| Package size | Fits: the limit is 500 MB | Fits |
| Duration | 300 s on Hobby, 800 s on Pro. Below the 12-minute worst case on Hobby | No function limit; a worker handles long jobs |
| Uploads | 4.5 MB request body by default | Set by us |
| Embedding model | Reloaded on each cold start | Stays loaded |
| Scheduled reminders and job worker | Needs extra services | Runs beside the API |

Measured on this computer, the search code with its model peaks at about **305 MB** of memory, before FastAPI and Firebase are added. A 512 MB server is therefore tight for the API and worker together.

### 8.2 Project layout

```text
frontend/            Next.js
backend/app/         main.py, api/, agents/, services/, database/, schemas/, core/, worker.py
backend/migrations/  Alembic
backend/tests/       pytest
docs/
```

Leave the Streamlit app where it is until the replacement is tested, then move it to `legacy_streamlit/`. Moving it now would break its imports and data paths for no benefit.

### 8.3 Database outline

- **Identity:** `institutions`, `users` (Firebase UID, role, institution, active), `student_profiles`, `faculty_profiles`
- **Academic:** `courses`, `course_faculty`, `enrolments`, `exam_marks`, `assessments`, `assessment_questions`, `attempts`, `attempt_answers`, `assignments`
- **Study (from the current app):** `study_subjects`, `documents`, `document_chunks`, `tasks`, `study_sessions`, `notes`, `chat_messages`, `asked_questions`
- **System:** `notifications`, `device_tokens`, `agent_runs`, `jobs`, `audit_logs`

**Access control:** FastAPI checks role, ownership and institution on every request. Row Level Security is a second barrier. Table owners and Supabase's service role normally bypass it, so FastAPI must connect with a restricted role and set the user's identity in each transaction. Tests must prove one institution cannot read another's rows.

**Roles:** stored in `users` and changed only by an administrator. The first administrator is created by a server-side script.

### 8.4 Moving the data

1. Back up the SQLite file and `data/libraries/`. Never modify the originals.
2. Import into a test Supabase project, mapping old IDs to new ones.
3. Compare row counts and recalculated scores.
4. Link each of the 2 old profiles to a Firebase account chosen by you.
5. Upload the documents again and rebuild the search index.

## 9. Risks and decisions

### 9.1 Risks

| Risk | Response |
|---|---|
| **Student data and Gemini.** On the unpaid service, Google may use content to improve its products, human reviewers may read it, and its terms say not to submit personal information. The terms also say the API may not be used in apps directed at, or likely to be accessed by, under-18s | Use a paid key before real students join. Send no names or IDs. Confirm students' ages with the institution |
| Scope: faculty and admin features are larger than the migration itself | Deliver the student app first, then faculty, then admin |
| Behaviour changes during refactoring | Convert the tests to pytest first |
| Student consent and privacy law | The institution must approve data use and retention |
| AI quizzes can contain mistakes | Label as practice; do not count towards official marks without faculty review |
| Push notifications differ between browsers; iPhones need the site installed to the home screen | Always keep the in-app notification list |

### 9.2 Decisions needed from you

| # | Question | Recommendation |
|---|---|---|
| 1 | Host FastAPI separately from Vercel? | Yes, on Render or similar |
| 2 | Store uploads in Supabase Storage and vectors in `pgvector`? | Yes. One system holds all the data |
| 3 | Are a student's own subjects the same as official courses? | Keep them separate, with an optional link. Otherwise students could edit official courses |
| 4 | Can faculty see private chats, notes and practice quizzes? | No to chats and notes. Show only topic-level practice results, and tell students |
| 5 | How are accounts created? | Admin invitation or import; no open sign-up |
| 6 | One institution or several at first? | Build for several, launch with one |
| 7 | Which time zone applies to old and new sessions? | `Asia/Kolkata` is only my guess. Please confirm |
| 8 | Fix B1 and B2 during Phase 3? | Yes. Both change current behaviour, so they need your approval |

### 9.3 Expected cost

Prices checked 2026-12-28. Gemini use, taxes and any domain are extra.

| Service | Demonstration | Real use |
|---|---|---|
| Supabase | Free: 500 MB database, **pauses after 1 week idle, no automatic backups** | From $25/month, with daily backups kept 7 days |
| Backend (Render) | Free or $7/month with 512 MB, which is tight | $25/month for 2 GB; a separate worker costs extra |
| Vercel and Firebase | To be confirmed in Phase 2 | To be confirmed; check that the Vercel plan allows institutional use |

Sources: [Vercel limits](https://vercel.com/docs/functions/limitations), [Supabase pricing](https://supabase.com/pricing), [Render pricing](https://render.com/pricing), [Gemini terms](https://aistudio.google.com/docs/terms), [Gemini models](https://aistudio.google.com/docs/models).

## 10. Migration checklist

- [x] Phase 1: Audit
- [x] Phase 2: Plan approved 2026-12-28, see `MIGRATION_PLAN.md`
- [x] Brought forward at the owner's request: first Next.js page live on Vercel (2026-12-28)
- [x] Phase 3: Tests converted to pytest, B1 and B2 fixed, page rules moved to `services/` (2026-12-28)
- [x] Phase 4: FastAPI backend (4a and 4b, 2026-12-28). Live Gemini check passed 2026-12-28
- [x] Phase 5: PostgreSQL, security rules, data rehearsal and private file storage (5a to 5c, 2026-12-28). The final move happens on switch day
- [x] Phase 6: Firebase Authentication and roles (backend built 2026-12-28; online on Render and tried with real accounts and large files)
- [ ] Phase 7: Next.js frontend (only a static first page exists)
- [ ] Phase 8: Push notifications
- [ ] Phase 9: Full workflow tests
- [ ] Phase 10: Deployment and production checks

Between Phases 4 and 6 the API has no real sign-in, so it must run **only on your computer** until Phase 6 is finished.
