# Migration Plan: Student Learning Assistant

Phase 2 of the move from Streamlit to a web platform. Written 2026-12-28 at commit `6216610`.
It builds on `MIGRATION_AUDIT.md`. Nothing in this plan has been built unless it says so.

## 1. Summary

- **Website:** Next.js on Vercel. The first page is already live.
- **Backend:** Python and FastAPI on Render. It runs your existing agents and is the only part that touches the database.
- **Data:** Supabase PostgreSQL, with private file storage in the same place.
- **Sign-in and push notifications:** Firebase.
- **Order:** student features first, because they already exist. Faculty comes next, then administrators.
- **Your Streamlit app keeps working** until the new one is tested and you decide to switch.

Approved 2026-12-28, including decisions 1 to 3 in section 10. Decisions 4 to 7 are still open.

**Progress:** steps 3, 4a, 4b, 5a and 5b are done. The rehearsal matched on every value (2026-12-28). Step 5c is done: the API uses PostgreSQL and private Supabase storage (2026-12-28). Step 6 has begun: the backend checks Firebase sign-ins and roles; the first accounts exist and the sign-in page is built; signing in works with real accounts; the backend is online on Render and both accounts sign in on the Vercel site (2026-12-28); an 80,000-word file was read there without a restart, in 10 minutes, and the live Gemini check passed. 7a has begun: files have their own worker, and the Today and Subjects pages are live, and so is the Library page. Planner, Study and Profile (daily limit, picture) are built, live since commit 1f2debf, which completes 7a. 7b has begun: the Quiz page is live; so is the Notes page (and notes inside a study session). The Chat page is live. The Progress page is live. Comparison with Streamlit: every feature in audit section 2 has a page; reminders are on every page, and links fill in the topic but do not start AI work by themselves (chosen on purpose, to save requests). Notes and quizzes inside a study session come with 7b. The user chose free plans for everything (2026-12-28). Memory measured in 4b: 410 MB at its highest on Windows, so the $7 server may fit but is tight. The Supabase test project is in Singapore; one database round trip took 55 ms from this computer. Step 7c is built and tested on this computer (2026-12-28): People, Courses, exams of any type with maximum marks, and import. It is online since commit e7b688f, with migration 0005 on Supabase. The user tried it and it works. Step 7d, part 1 is built and tested on this computer (2026-12-28): exam marks, assignments, support list, and the student's Marks page. The support rules the user chose: average below 40%, two or more absences, two or more assignments not handed in; the "fell by 15 points" rule in section 3 is not used. It is online, with migration 0006 on Supabase; the user tried it and it works. Part 2, class quizzes, is built and tested on this computer (2026-12-29): written by faculty or drafted with AI from a file or pasted text, opened only after faculty confirm they checked it, handed in once, scored by the database, and shown to students after the results are released. They do not count for the support list. It is online, with migration 0007 on Supabase; the user has not yet said whether it works. Step 7e is built and tested on this computer (2026-12-30): an Overview page with totals by department and course, and an Activity page showing who changed marks, exams and accounts. A course belongs to the departments of its faculty. Courses where fewer than 5 students have results are hidden and left out of every total. Private study is shown only as a 7-day total. It is online, with migration 0008 on Supabase; the user still has to try it. Step 8, part 1 is built and tested on this computer (2026-12-30): a Notifications page and a count in the Reminders box, for new assignments, new class quizzes and published or changed results. The database writes them, never with marks in them. It is online, with migration 0009 on Supabase; the user still has to try it. Announcements had no page then; they were built on 2026-12-30, after step 10: faculty write to their courses, administrators to a course or the whole college, and students are notified. Part 2 is built and tested with a real message to a real browser (2026-12-30): push messages, and reminders made by the database, which also wakes the free server; the user still has to try it on a phone. Step 9 is done (2026-12-30): see `TEST_REPORT.md`. The free server suits about 20 active students; 100 need at least Render's $7 plan. Step 10 has begun: the security review is done and its fixes are online (2026-12-30), and the guides are written. The user decided not to go back to Streamlit (2026-12-30): the new website is the one in use, and there is no final data move. The data copied on 2026-12-28 stays as it is. On 2026-12-31 the user found the student pages too cluttered: the Planner and Study pages and the next activity were removed, and Library and Subjects became part of Notes, with one page for each subject (migration 0014). The backend keeps the old requests and saved tasks. The same day, Today became the student's start page for college work (tasks due, updates, attendance), and faculty got an Attendance page (migration 0015). Sharing practice (section 4) is built and tested on this computer (2026-12-31): a student can link a subject to a course, and its faculty then see practice results by topic and a summary of the last 7 days. It is online, with migration 0013 on Supabase; the user still has to try it.

## 2. How the parts fit together

```text
Browser (Next.js on Vercel)
   |-- signs in with --------> Firebase Authentication
   |-- sends its token to ---> FastAPI (Render) ---> Supabase PostgreSQL + private files
                                   |-------------> Gemini
                                   |-------------> Firebase Cloud Messaging --> push to browser
                                   '-- job worker: notes, quizzes, plans, file indexing, reminders
```

| Part | Does | Never does |
|---|---|---|
| Browser | Shows pages, signs in, calls FastAPI | Talk to Supabase or Gemini, decide roles, hold secrets |
| FastAPI | Checks every request, runs agents, reads and writes data | Trust a role or student ID sent by the browser |
| Worker | Slow AI jobs and scheduled reminders | Accept requests from the internet |
| Firebase | Proves who someone is, delivers push messages | Store academic records |

**Why the backend is not on Vercel:** AI jobs can run longer than its limits, the search model would reload often, and reminders need something that stays on. The audit (8.1) has the details.

### Folders

```text
frontend/             Next.js (exists)
backend/
  app/main.py         starts the API
  app/api/            one file per area: subjects, library, quizzes, marks...
  app/services/       rules shared by the API and worker
  app/agents/         your existing agents
  app/database/       models and queries
  app/core/           settings, sign-in checks, logging, clock
  app/worker.py       runs jobs and reminders
  migrations/         database changes, in order (Alembic)
  tests/
docs/
app.py, ui/, agents/...   the Streamlit app, where it is now
```

The backend starts from a **copy** of the current agents. From then on, the Streamlit version is frozen: it gets serious fixes only. This stops backend work from breaking the app you use. After the switch, Streamlit moves to `legacy_streamlit/`.

## 3. Agents

No agent is replaced with fixed answers, and the existing prompts and rules are kept.

| Agent | Built from | New work |
|---|---|---|
| Academic Performance Analysis | `performance_agent` | Add official marks, kept separate from practice scores |
| Adaptive Study Planning | `time_agent`, `subject_planner`, `topic_planner` | None in the rules |
| Assessment Management | `quiz_agent` | Class quizzes that faculty write, or generate and then review |
| Central Coordinator | `coordinator` | Record what it decided and why |
| Study Engagement Monitoring | `time_agent` reminders and study minutes | Study days, missed sessions and inactivity per week |
| Academic Intervention | `recommendation_agent` | A support list for faculty, with the reason shown |
| Institutional Analytics | **New** | Totals by course and department |
| Notes; Ask your notes | `notes_agent`, `retrieval_agent` | None in the rules |

**Support list rules (first version, to be agreed with faculty):** a student appears if their average in a course is under 40%, their results fell by 15 points or more, or they missed two deadlines. These are fixed rules, not AI, so faculty can see exactly why someone is listed. The list never triggers a penalty.

**Groups under 5 students** are not shown in administrator analytics, so a total cannot reveal one person's result.

## 4. Who can see and do what

Every person belongs to one institution and can never see another's data.

| Data | Student | Faculty | Administrator |
|---|---|---|---|
| Own files, notes, chats, tasks | Full control | No access | No access |
| Practice quizzes | Own, in full | Topic-level results, own courses only | Totals only |
| Class quizzes and assignments | Take them; see own results once released | Create, review, release; own courses | View |
| Official marks | View own, once published | Enter and correct; own courses | View; corrections are logged |
| Study activity | Own | Weekly summary, own courses | Totals only |
| Support list | Not shown as a label; receives helpful suggestions | Own courses | Numbers only |
| Accounts, roles, courses, enrolment | No | No | Manage |

**Students are told** on first sign-in, in plain words, what faculty can see.

How practice results reach faculty: a student's own subject stays private unless **the student links it to an official course**. Only linked subjects share topic-level results.

"No access" for administrators means the app gives them no way to open private material. Whoever runs the database could still technically reach it, so that access must be limited to one or two named people.

## 5. Sign-in

1. An administrator adds a person by email, or imports a list. The backend creates the Firebase account and the matching `users` row with a role.
2. The person sets a password through Firebase's reset email.
3. The website sends the Firebase token with each request. Firebase renews it automatically.
4. FastAPI verifies the token, finds the person in `users`, and checks they are active and allowed to do this.

- **Roles live in our database, not in the browser or token.** A role change or deactivation works on the next request.
- **There is no open sign-up.** A Firebase account without a `users` row is refused.
- The **first administrator** is created by a script run by you.
- An expired session returns the person to the sign-in page. Signing out also removes that device's push registration.
- Administrators cannot remove the last active administrator.

## 6. Database

All tables have an ID and created/updated times. All except `institutions` also have `institution_id`, and links between tables include it, so a record cannot point to another institution's record. Times are stored in UTC and shown in the institution's time zone, starting with `Asia/Kolkata`.

### People and courses

| Table | Main contents |
|---|---|
| `institutions` | Name, time zone |
| `users` | Firebase ID, email, name, role, active |
| `student_profiles` | Roll number, programme, year, avatar, daily limit |
| `faculty_profiles` | Employee number, department |
| `courses` | Code, name, term |
| `course_faculty`, `enrolments` | Who teaches and who studies each course |

### Official academic records

| Table | Main contents |
|---|---|
| `exams` | Course, name, type (written, practical, internal), date, maximum marks |
| `exam_marks` | Exam, student, marks or absent, entered by, published. One row per student per exam |
| `assignments`, `assignment_submissions` | Deadline, instructions; handed-in status and marks |
| `quizzes` | Type (**practice** or **class**), owner, topic, status, open and close times |
| `quiz_questions` | Question, options, correct answer, explanation |
| `quiz_attempts`, `attempt_answers` | Each attempt, answer and score |
| `announcements` | Course, author, text |

Practice and class quizzes share tables but are never added together. **Correct answers are not sent to the browser before submission.**

### Private study, from the current app

| New table | Comes from |
|---|---|
| `study_subjects` | `subjects`, plus an optional link to a course |
| `documents`, `document_chunks` | Library files and the search index (384-number vectors) |
| `tasks`, `study_sessions` | `tasks`, `study_schedules`, including finish times |
| `notes`, `note_highlights` | `saved_notes`; highlights currently exist only in the browser |
| `chat_messages`, `asked_questions` | `interactions`, `asked_questions` |

### System

| Table | Purpose |
|---|---|
| `jobs` | Waiting, running, finished and failed background work |
| `agent_runs` | Which agent ran, its result type, time taken and AI usage. No private text |
| `notifications`, `device_tokens` | Notification history and push registrations |
| `audit_logs` | Role changes, deactivations, marks entered or changed, with old and new values |

`topic_performance` and `analysis_results` are not moved, because they can be recalculated.

### Two locks on every record

1. **FastAPI** checks role, ownership and institution.
2. **PostgreSQL Row Level Security** checks again. FastAPI connects with a restricted account and sets the current person inside each transaction.

The worker follows the same rules: each job runs as the person it belongs to. Supabase's public Data API is switched off, since the browser never uses it. Automated tests will try to read and change another student's, course's and institution's data, and must fail.

### Moving your current data

1. Back up the SQLite file and `data/libraries/`. The originals are only ever read.
2. Rehearse on a test database. Compare row counts, scores and mastery with the old app.
3. You choose which account each of the 2 existing profiles belongs to.
4. On switch day, stop using Streamlit, run the import once more on an empty database, and compare again.

Two limits: old quizzes kept only their score and wrong answers, so the full quizzes cannot be rebuilt. Sessions finished before 2026-12-28 have no finish time; it stays empty and their scheduled day is used.

Until switch day, the new system holds **test copies only**. Your real records stay in one place.

## 7. Backend

| Area | Main requests |
|---|---|
| `/health` | Is it running; is the database reachable |
| `/me` | Profile, daily limit, avatar |
| `/today` | Statistics and next activity |
| `/subjects`, `/documents` | Subjects, exam dates, files, mastery |
| `/tasks`, `/schedule`, `/sessions` | Tasks, build schedule, mark done |
| `/notes`, `/chat` | Notes, highlights, questions about own files |
| `/quizzes`, `/attempts` | Generate, take, submit, review |
| `/courses`, `/exams`, `/marks`, `/assignments` | Faculty work and the student's view of it |
| `/admin/...` | People, courses, enrolment, analytics, audit log |
| `/notifications`, `/devices` | History, read status, push registration |
| `/jobs/{id}` | Progress of slow work |

**Slow work:** the website asks for notes, for example, and gets a job number at once. It then checks progress. Jobs are kept in PostgreSQL, so a restart does not lose them, and no extra service is needed. A failed job shows a clear message and can be retried.

- For a **demonstration**, the worker runs inside the API's server to save money.
- For **real use**, it can run as its own service with the same code.

**Starting limits**, all adjustable:

| Limit | Value |
|---|---|
| File size | 10 MB |
| Storage per student | 100 MB |
| AI requests per student per day | 40 |
| Jobs running at once per student | 1 |

**Other protections:** only our website's address may call the API from a browser; inputs are checked; errors shown to users contain no technical details; logs contain IDs, not names, questions or notes.

## 8. Notifications

Every notification is first saved to the database, so the in-app list is complete even when push fails.

| Event | Sent to |
|---|---|
| Study session starting, exam or deadline near | Student |
| New assignment, class quiz or announcement | Students in the course |
| Marks or results published | Student |
| Support suggestion | Student; faculty see the support list |

- Push is optional and is requested only after someone presses a button.
- Push text on a locked screen never includes marks or private details: "Your DBMS result is available".
- Each reminder has a unique key, so a restart cannot send it twice.
- Registrations that Firebase reports as dead are deleted.
- On iPhones, the site must first be added to the home screen.

## 9. Build order

Each step ends with something you can try, passing tests, and your go-ahead. Phase numbers match your original request.

| Step | What gets built | You can check |
|---|---|---|
| **3** | Move remaining rules out of `ui/`: today's statistics, missed sessions, duplicate names, day counts | Streamlit behaves exactly as before |
| **4a** | FastAPI with health, subjects, tasks, schedule and progress | Try requests on the automatic API page |
| **4b** | Library, notes, chat, quizzes and jobs. Measure memory use | Generate notes and a quiz through the API |
| **5a** | PostgreSQL tables, security rules and isolation tests | Test report |
| **5b** | Rehearse moving a copy of your data | Old and new numbers side by side |
| **6** | Firebase sign-in, roles and first administrator. **Then the backend goes online for the first time** | Sign in as each role; blocked pages stay blocked |
| **7a** | Student website: Today, Subjects, Library, Planner, Study | Use it on your phone and computer |
| **7b** | Student website: Notes, Chat, Quiz, Progress. Compare every feature with Streamlit | Checklist from audit section 2 |
| **7c** | Administrator: people, courses, enrolment, import | Add a class |
| **7d** | Faculty: marks, class quizzes, assignments, support list | Enter marks; see them as a student |
| **7e** | Institutional dashboard and activity log | Totals match the records |
| **8** | Notification list, reminders and push | Receive a reminder on your phone |
| **9** | Complete journeys tested across all roles; load test; restore a backup | Test report |
| **10** | Security review, `README.md`, `DEPLOYMENT.md`, `.env.example`, final data move | Your decision to switch |

Two choices behind this order:

- **The API stays on your computer until step 6.** Before then it uses a pretend test user, and that mode refuses to start on a server.
- **Administrator comes before faculty,** because faculty pages need courses and enrolled students.

**A good point for a first demonstration** is after 7b: sign-in plus everything the current app does. After 7d, all three roles can be shown.

Website changes will go to a separate Git branch first. That gives a preview link to check before the live site changes.

## 10. Decisions for you

### Before work starts

| # | Question | My recommendation |
|---|---|---|
| 1 | Is the build order right, with student features first? | Yes. They exist already and carry the least risk |
| 2 | Is the table in section 4 right about what faculty and administrators can see? | Yes, but show it to your project guide |
| 3 | Can the Streamlit app be frozen, apart from serious fixes? | Yes. Otherwise every change must be made twice |

### Later

| # | Question | Needed by |
|---|---|---|
| 4 | Will any students be **under 18**? Gemini's terms rule out apps likely to be used by under-18s, so a "yes" means changing AI provider or limiting access. **Answered 2026-12-28: no.** Only students aged 18 or over may be given accounts | Step 6 |
| 5 | Which exam types and maximum marks does your college use? | Decided: administrators set them per course |
| 6 | Are the support list rules in section 3 right? | Step 7d |
| 7 | How long should records be kept after a student leaves? **Answered 2026-12-30:** private study data is deleted 90 days after the account is switched off. Official marks stay; the institution decides how long | Step 10 |

## 11. Accounts and cost

Do not create anything yet. I will give exact steps when each is needed.

| When | Account | Cost to begin |
|---|---|---|
| Done | GitHub, Vercel | Free |
| Step 5a | Supabase | Free |
| Step 6 | Firebase | Free |
| Step 6 | Render | Free or $7 a month |
| Before other students join | Paid Gemini key | Pay per use |

| Monthly cost (US$) | Trying it | Demonstration | Real use |
|---|---|---|---|
| Vercel | 0 | 0 | 20 |
| Render | 0 | 7 | 25 |
| Supabase | 0 | 0 | 25 |
| **Total before Gemini and tax** | **0** | **7** | **70** |

- **Trying it, $0:** Render's free server sleeps after 15 minutes without visitors, so the first visit is slow. Supabase makes the reminders and wakes the server when one has to be sent.
- **Demonstration, $7:** stays on, but 512 MB of memory is tight. If step 4b shows it does not fit, the choice is a larger server ($25) or a lighter way of searching.
- **Supabase free** pauses after a week without use and has no automatic backups. Never keep the only copy of real records there.
- **Real use, $70:** a separate worker would add about $25.
- **Vercel's free plan** is for personal or non-commercial use. A college project should fit, but an institution should plan for Pro.
- **Firebase:** sign-in and push should be free at this size. Its pages disagree on the free limit (50,000 monthly or 3,000 daily users), but either is ample. I could not find the limit on password emails, so I will check it before any bulk import.
- **Gemini:** `gemini-3.5-flash-lite` costs $0.30 per million input tokens and $2.50 per million output tokens. A request with 5,000 in and 2,000 out costs about $0.0065. My rough estimate for 100 students making 3 requests a day is **$60 a month**. I will replace this with measured usage in step 4b.

## 12. Safety and running it

| Topic | Plan |
|---|---|
| Secrets | Only in Render's settings and your local `.env`. Never in `frontend/`, Git or chat |
| Personal data and AI | Names, emails and roll numbers are never added to prompts. A student's own files may contain them, which is why the paid key is required: Google says paid use is not used to improve its products |
| Backups | Supabase Pro keeps daily database backups for 7 days. They do not cover uploaded files, so those need a separate weekly copy |
| Recovery | Written steps, and one practice restore in step 9 |
| Leaving users | Deactivated at once; data deleted later under decision 7 |
| Monitoring | Health check, failed-job count and AI spending, with an email alert |
| Load test | Proposed target: 100 students at once, with normal pages under 1 second |
| AI mistakes | Practice quizzes are labelled as practice. A class quiz made with AI cannot open until faculty approve it |

**Indian privacy law:** the Digital Personal Data Protection Rules were notified in November 2025, and most duties are reported to begin around 13 May 2027. Educational institutions have some exemptions for children's data, but they are limited. This is not legal advice: the institution must confirm consent, notices and retention.

**Not production-ready until** step 10 is complete, the institution has approved data use, and a restore has been tested. Working on a laptop or in a demonstration is not enough.

## 13. Main risks

| Risk | Response |
|---|---|
| The project is large: faculty and administrator parts are new | Useful stopping points after 7b and 7d |
| The new site loses something Streamlit does | Compare feature by feature before switching |
| One person sees another's data | Two locks, plus tests that try to break in |
| Memory is too small for the search model | Measure in 4b, before paying |
| AI costs grow | Daily limits, usage records and a spending alert |
| A service changes its price or terms | Check again before each sign-up |

## Sources

Checked 2026-12-28 through search results. Prices will be checked again on the live pages before you sign up.

- [Vercel Hobby plan](https://vercel.com/docs/plans/hobby), [Vercel plans](https://vercel.com/docs/plans)
- [Render pricing](https://render.com/pricing)
- [Supabase pricing](https://supabase.com/pricing), [connecting to Supabase](https://supabase.com/docs/guides/database/connecting-to-postgres)
- [Firebase pricing](https://firebase.google.com/pricing), [Firebase Authentication](https://firebase.google.com/docs/auth), [web push setup](https://firebase.google.com/docs/cloud-messaging/web/get-started)
- [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [Gemini 3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite), [Gemini terms](https://aistudio.google.com/docs/terms)
- [DPDP Rules overview, Bar and Bench](https://www.barandbench.com/law-firms/view-point/meity-notifies-final-digital-personal-data-protection-rules-2025), [SCC Online](https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/)
