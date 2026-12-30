import { app } from "./firebase";

// Public by design. The other half of the key stays with Firebase
const KEY = "BGrfdQnMiNRo6qktDBNejSpQLWP5pMH55IJaKtWtV9HOHKa1vJqAUA9zeIuCQ9aY6PNgGDcT3iqkWmO075-tFro";
const SAVED = "push-device"; // who turned messages on in this browser

type Request = (path: string, method?: string, body?: unknown) => Promise<unknown>;
type Saved = { id: string; person: number };

export type PushState = "off" | "on" | "blocked" | "unsupported" | "needs-home-screen";

function saved(): Saved | null {
  try {
    return JSON.parse(localStorage.getItem(SAVED) ?? "null");
  } catch {
    return null;
  }
}

const library = () => import("firebase/messaging");

export async function pushState(person: number): Promise<PushState> {
  const { isSupported } = await library();
  if (!(await isSupported())) {
    // iPhones and iPads offer push only to sites on the home screen. New iPads call themselves Macs
    const apple =
      /iPhone|iPad/.test(navigator.userAgent) ||
      (navigator.userAgent.includes("Mac") && navigator.maxTouchPoints > 1);
    const installed = window.matchMedia("(display-mode: standalone)").matches;
    return apple && !installed ? "needs-home-screen" : "unsupported";
  }
  if (Notification.permission === "denied") return "blocked";
  return Notification.permission === "granted" && saved()?.person === person ? "on" : "off";
}

/** Registers this browser with Firebase and then with our backend. */
async function register(person: number, request: Request) {
  const { getMessaging, onRegistered, register: start } = await library();
  await navigator.serviceWorker.register("/push-worker.js", { updateViaCache: "none" });
  const worker = await navigator.serviceWorker.ready;
  const messaging = getMessaging(app());
  const id = await new Promise<string>((resolve, reject) => {
    setTimeout(() => reject(new Error("Firebase did not answer")), 30_000);
    onRegistered(messaging, resolve);
    start(messaging, { vapidKey: KEY, serviceWorkerRegistration: worker }).catch(reject);
  });
  const old = saved();
  if (old && old.id !== id) await request("/devices", "DELETE", { id: old.id });
  await request("/devices", "PUT", { id });
  localStorage.setItem(SAVED, JSON.stringify({ id, person }));
}

/** Asks for permission first. Call it from a button, or browsers refuse. */
export async function turnOn(person: number, request: Request): Promise<PushState> {
  const answer = await Notification.requestPermission();
  if (answer !== "granted") return answer === "denied" ? "blocked" : "off";
  await register(person, request);
  return "on";
}

/** This browser stops getting messages, even if the backend cannot be reached now. */
export async function turnOff(request: Request) {
  const old = saved();
  if (!old) return;
  localStorage.removeItem(SAVED);
  const { getMessaging, unregister } = await library();
  await Promise.allSettled([
    request("/devices", "DELETE", { id: old.id }),
    unregister(getMessaging(app())),
    navigator.serviceWorker
      .getRegistration()
      .then((worker) => worker?.pushManager.getSubscription())
      .then((subscription) => subscription?.unsubscribe()),
  ]);
}

/** On every visit: registrations can change, and somebody else may have signed in. */
export async function keepPush(person: number, request: Request) {
  const old = saved();
  if (!old) return;
  if (old.person !== person || Notification.permission !== "granted") await turnOff(request);
  else await register(person, request);
}

export async function sendTest(request: Request) {
  await request("/devices/test", "POST", { id: saved()?.id });
}
