# Study Assistant frontend

Next.js + TypeScript, hosted on Vercel. It has an intro page, a sign-in page and a first
signed-in page. Everything else is still to be built.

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
| `app/home` | The first page after signing in |
| `lib` | The backend's address, requests to it, and Firebase |

## Vercel settings

Import the GitHub repository and set **Root Directory** to `frontend`. Vercel detects
Next.js by itself. Set `NEXT_PUBLIC_API_URL` to the
backend's address once it is online. Until then, the site says that sign-in is not open.

Never put a secret in a variable that starts with `NEXT_PUBLIC_`: visitors can read those.
