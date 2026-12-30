"use client";

import { onAuthStateChanged, signOut, type User } from "firebase/auth";
import { useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { api, ApiError, type Account } from "./api";
import { auth } from "./firebase";
import { turnOff } from "./push";

type Request = <T>(path: string, method?: string, body?: unknown) => Promise<T>;
type Session = { account: Account; request: Request };

/** Sent after something was changed, so that the reminders can follow. */
export const CHANGED = "records-changed";

const UPLOAD_LIMIT = 10 * 60_000; // milliseconds

const SessionContext = createContext<Session | null>(null);

/** The signed-in person, and a way to ask the backend something as them. */
export function useSession() {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession only works on signed-in pages");
  return session;
}

/** Messages stop on this device too, unless the backend takes too long to hear about it. */
export async function leave() {
  await Promise.race([
    turnOff(request).catch(() => {}),
    new Promise((resolve) => setTimeout(resolve, 4_000)),
  ]);
  await signOut(auth());
}

/** Words for a problem that are safe to show. */
export function explain(error: unknown) {
  return error instanceof ApiError ? error.message : "Something went wrong. Try again.";
}

async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const user = auth().currentUser;
  if (!user) throw new ApiError(401, "Sign in again");
  try {
    if (body instanceof FormData) {
      // Files on a slow connection need longer. The browser adds the right headers itself
      return await api<T>(user, path, { method, body, signal: AbortSignal.timeout(UPLOAD_LIMIT) });
    }
    const answer = await api<T>(user, path, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (method !== "GET") window.dispatchEvent(new Event(CHANGED));
    return answer;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) await signOut(auth());
    throw error;
  }
}

export type View =
  | { kind: "loading" }
  | { kind: "ready"; account: Account }
  | { kind: "problem"; text: string; canRetry: boolean };

/** Finds out who is signed in. Sends everyone else to the sign-in page. */
export function useAccount() {
  const router = useRouter();
  const [view, setView] = useState<View>({ kind: "loading" });
  // Goes up when the person or page changes, so a late answer is never shown to someone else
  const turn = useRef(0);

  const load = useCallback(async (user: User) => {
    const mine = ++turn.current;
    setView({ kind: "loading" });
    let next: View;
    try {
      next = { kind: "ready", account: await api<Account>(user, "/account") };
    } catch (error) {
      if (mine !== turn.current) return;
      if (error instanceof ApiError && error.status === 401) {
        await signOut(auth());
        return;
      }
      next = {
        kind: "problem",
        text: explain(error),
        canRetry: !(error instanceof ApiError && error.status === 403),
      };
    }
    if (mine === turn.current) setView(next);
  }, []);

  useLayoutEffect(() => {
    const forget = () => {
      turn.current++;
      setView({ kind: "loading" });
    };
    const stop = onAuthStateChanged(auth(), (user) => {
      if (user) {
        load(user);
      } else {
        forget();
        router.replace("/sign-in");
      }
    });
    return () => {
      stop();
      // Next.js keeps a page it has left, so personal details may not stay behind
      forget();
    };
  }, [load, router]);

  const retry = useCallback(() => {
    const user = auth().currentUser;
    if (user) load(user);
  }, [load]);

  return { view, retry };
}

/** Everything inside is removed as soon as the person signs out or changes. */
export function SessionProvider({ account, children }: { account: Account; children: ReactNode }) {
  return (
    <SessionContext key={account.id} value={{ account, request }}>
      {children}
    </SessionContext>
  );
}
