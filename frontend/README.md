# Study Assistant frontend

Next.js + TypeScript, hosted on Vercel. Currently one static page; no backend is connected.

Run these inside `frontend/`:

| Command | What it does |
|---|---|
| `npm install` | Downloads the packages |
| `npm run dev` | Starts the site at http://localhost:3000 for development |
| `npm run lint` | Checks the code for common mistakes |
| `npm run build` | Makes the production version, as Vercel does |

## Vercel settings

Import the GitHub repository and set **Root Directory** to `frontend`. Vercel detects
Next.js by itself. No environment variables are needed yet.

Never put a secret in a variable that starts with `NEXT_PUBLIC_`: visitors can read those.
