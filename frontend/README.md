# Study Assistant frontend

Next.js + TypeScript, hosted on Vercel. It has an intro page, a sign-in page, and the
Today, Subjects, Library, Planner, Study, Notes,
Chat, Quiz, Progress and Marks pages, a profile bubble, with reminders on each, for students. Everything else is still to be built.

Run these inside `frontend/`:

| Command | What it does |
|---|---|
| `npm install` | Downloads the packages |
| `npm run dev` | Starts the site at http://localhost:3000 for development |
| `npm run lint` | Checks the code for common mistakes |
| `npm run build` | Makes the production version, as Vercel does |

While developing, the site expects the backend at http://localhost:8000. Start it first: see
`backend/README.md`.

| Folder | Purpose |
|---|---|
| `app/sign-in` | Signing in and asking for a new password |
| `app/(app)` | Every signed-in page. `(student)` holds the ones only students see |
| `components` | The menu and frame around signed-in pages, and shared styles |
| `lib` | The backend's address, requests to it, slow jobs, and Firebase |

## Vercel settings

Import the GitHub repository and set **Root Directory** to `frontend`. Vercel detects
Next.js by itself. Set `NEXT_PUBLIC_API_URL` to the
backend's address once it is online. Until then, the site says that sign-in is not open.

Never put a secret in a variable that starts with `NEXT_PUBLIC_`: visitors can read those.
