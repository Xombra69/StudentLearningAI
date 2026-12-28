// Where the backend is. On Vercel, NEXT_PUBLIC_API_URL sets it once the backend is online.
// Until then it is empty there, and the site says that sign-in is not open.
export const API_URL = (
  process.env.NEXT_PUBLIC_API_URL ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "")
).replace(/\/+$/, "");

export const signInIsOpen = API_URL !== "";

/** The free server sleeps when nobody uses it. This starts waking it before it is needed. */
export function wakeServer() {
  fetch(`${API_URL}/health`, { mode: "no-cors", cache: "no-store" }).catch(() => {});
}
