# Study Assistant frontend

Next.js + TypeScript, hosted on Vercel. Students, faculty and administrators each have their own pages.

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
| `app/(app)` | Every signed-in page. `(student)`, `(faculty)` and `(admin)` hold the ones only that role sees |
| `components` | The menu and frame around signed-in pages, and shared styles |
| `public/push-worker.js` | Shows messages, also when the site is closed |
| `next.config.ts` | What the browser may load and contact. A new outside service must be added here |
| `lib` | The backend's address, requests to it, slow jobs, and Firebase |

## Vercel settings

See part 6 of [DEPLOYMENT.md](../DEPLOYMENT.md). Without `NEXT_PUBLIC_API_URL`, the site says that
sign-in is not open.

Never put a secret in a variable that starts with `NEXT_PUBLIC_`: visitors can read those.
