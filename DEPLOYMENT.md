# Putting it online

Do the parts in order the first time. For a change to a site that is already online, go straight to
[Updating](#updating). Commands are for Windows and run in the `backend` folder, after the backend
installation in [README.md](README.md).

Everything here can start on free plans. Their limits are [below](#limits-of-the-free-plans).

**Secrets** belong only in `backend/.env`, `backend/firebase-admin.json` and Render's settings page.
Never put them in Git, in `frontend`, in a chat or in a screenshot.

## 1. Supabase: records and files

1. Make a project at https://supabase.com. Singapore is the region `render.yaml` uses; keep both the same.
   Save the database password.
2. In the project's API settings, switch the **Data API** off. The website never uses it.
3. Copy `.env.example` to `.env`:

   ```
   copy .env.example .env
   ```

4. Press **Connect**, copy the **Session pooler** address, and put it in `.env` as `DATABASE_URL`,
   with the password filled in.
5. In the project's API keys, copy a **secret key** (it starts with `sb_secret_`) into `.env` as
   `SUPABASE_SECRET_KEY`.
6. Create the tables, the API's own restricted login, and the private place for files:

   ```
   .venv\Scripts\python scripts\setup_database.py
   .venv\Scripts\python scripts\setup_storage.py
   ```

`DATABASE_URL` can change everything. It stays on your computer and never goes to Render.

## 2. Firebase: sign-in and messages

1. Make a project at https://console.firebase.google.com and add a **web app** to it.
2. In Authentication, switch on **Email/Password**.
3. In Project settings, Service accounts, generate a private key. Save it as
   `backend/firebase-admin.json`. This is a secret.
4. For a project other than the present one, put the web app's values in `frontend/lib/firebase.ts`.
   In Project settings, Cloud Messaging, make a **Web Push certificate** and put its key in
   `frontend/lib/push.ts`. These values are public, not secrets.

## 3. Gemini: the AI

Make a key at https://aistudio.google.com and put it in `.env` as `GEMINI_API_KEY`. Use a **paid** key
before real students join: Google may use what is sent with a free key to improve its products, and
students' files can hold personal details.

## 4. The first administrator

```
.venv\Scripts\python scripts\accounts.py admin
```

It asks for the college's name if there is none yet, then the person's name and email address.
Firebase emails a link for choosing a password. This also closes open sign-up, and asks for at least
10 characters in new passwords. This administrator adds everybody else on the People page.

## 5. Render: the backend

1. In `render.yaml`, set `WEB_ORIGINS` to the website's address. If you do not know it yet, come back
   to this after part 6. Commit and push.
2. At https://render.com choose **New**, **Blueprint**, and pick this GitHub repository.
3. Fill in the four secrets it asks for:

   | Name | Where it is |
   |---|---|
   | `APP_DATABASE_URL` | `backend/.env`. Part 1 wrote it there |
   | `SUPABASE_SECRET_KEY` | `backend/.env` |
   | `GEMINI_API_KEY` | `backend/.env` |
   | `FIREBASE_ADMIN_JSON` | Everything inside `backend/firebase-admin.json` |

4. When it has started, open its address with `/health` at the end. It should say
   `{"status":"ok","database":"ok"}`.

The backend refuses to start with unsafe settings. Its log then says exactly what to change.

## 6. Vercel: the website

1. At https://vercel.com import the repository, and set **Root Directory** to `frontend`.
2. Add the setting `NEXT_PUBLIC_API_URL` with the backend's address, for example
   `https://student-learning-api-jbzl.onrender.com`.
3. Deploy. After changing this setting later, deploy again: it is built into the pages.

If the website's address differs from `WEB_ORIGINS` in `render.yaml`, correct it there and push.

## 7. Reminders

Let the database make reminders and wake the sleeping server when a message is waiting:

```
.venv\Scripts\python scripts\setup_reminders.py https://address-of-the-backend
```

## 8. Check it

- Sign in as the administrator, then add a teacher, a student and a course.
- As the student, add a file and ask a question about it.
- On a phone, open Notifications, turn messages on and send a test.

## Updating

Pushing to `main` puts the website online in about a minute and the backend in a few minutes. So first:

1. Run the checks in [README.md](README.md#check-it).
2. Save a backup:

   ```
   .venv\Scripts\python scripts\backup.py save
   ```

3. If there is a new file in `backend/migrations/versions`, update the live database **before** pushing:

   ```
   .venv\Scripts\python -m alembic upgrade head
   ```

4. Push, wait, and open `/health` and the website.

**To go back** to the previous version, run `git revert` on the bad commit and push. Vercel can also
bring back an earlier deployment at once from its Deployments page. Neither undoes a database change:
write a new migration for that.

## Every week

Supabase's free plan makes no backups. Run `scripts\backup.py save` and copy the file somewhere safe
that is not this computer. It holds everybody's personal records. Restoring is explained in
[backend/README.md](backend/README.md#backups).

Delete backups older than 90 days. The website deletes a departed student's private study data 90 days
after their account is switched off, but old backups still hold it.

## When something is wrong

| What you see | What to do |
|---|---|
| The first page is slow | The free server was asleep. It needs about a minute |
| The site says sign-in is not open | `NEXT_PUBLIC_API_URL` is missing in Vercel. Set it and deploy again |
| Pages load but no data does | Open `/health`. If it is fine, compare `WEB_ORIGINS` with the website's exact address, without a `/` at the end |
| `/health` fails | Look at Render's log. Check that Supabase has not paused the project |
| "This account has no access" | An administrator switched the account off, or it was made in Firebase and not on the People page |
| No email arrives | Check the spam folder, then send it again from the People page |
| The AI does not answer | Check the Gemini key and its limits. See the use with `scripts\ai_usage.py` |
| The browser blocks a new outside service | Add its address to the list in `frontend/next.config.ts` |

## If a secret leaks

Replace it at once, then put the new one in `backend/.env` (or `firebase-admin.json`) and in Render:

- **Supabase secret key, Gemini key, Firebase key:** make a new one on that service's page and delete
  the old one.
- **`APP_DATABASE_URL`:** delete its line from `.env` and run `scripts\setup_database.py`. It makes a new
  password, and the old one stops working.
- **`DATABASE_URL`:** reset the database password in Supabase.

## Limits of the free plans

| Service | Limit |
|---|---|
| Render | Sleeps after 15 minutes without visitors. Good for about 20 students at once |
| Supabase | Pauses after a week without use. No backups |
| Vercel | For personal and non-commercial use |

For a whole class of 100, Render's $7 plan is the first step up: see [TEST_REPORT.md](TEST_REPORT.md).

Before real use, the college must also approve how students' data is used and how long it is kept.
