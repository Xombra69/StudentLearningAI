"use client";

import { onAuthStateChanged, signOut, type User } from "firebase/auth";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { api, ApiError, type Account } from "@/lib/api";
import { auth } from "@/lib/firebase";
import styles from "./home.module.css";

const ROLES = { student: "Student", faculty: "Faculty", admin: "Administrator" };

const SLOW = 5_000; // milliseconds before we explain the wait

type View =
  | { kind: "loading" }
  | { kind: "ready"; account: Account }
  | { kind: "problem"; text: string; canRetry: boolean };

function Loading() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW);
    return () => clearTimeout(timer);
  }, []);
  return (
    <p role="status">
      {slow
        ? "The study server is waking up. This can take about a minute."
        : "Loading your account…"}
    </p>
  );
}

export default function AccountHome() {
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
        text: error instanceof ApiError ? error.message : "Something went wrong. Try again.",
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

  function retry() {
    const user = auth().currentUser;
    if (user) load(user);
  }

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <Image src="/logo.svg" alt="Study Assistant" width={240} height={40} priority />
        <button type="button" onClick={() => signOut(auth())} className={styles.button}>
          Sign out
        </button>
      </header>
      <main aria-busy={view.kind === "loading"}>
        {view.kind === "loading" && <Loading />}
        {view.kind === "problem" && (
          <div className={styles.card}>
            <p role="alert">{view.text}</p>
            {view.canRetry && (
              <button type="button" onClick={retry} className={styles.button}>
                Try again
              </button>
            )}
          </div>
        )}
        {view.kind === "ready" && (
          <>
            <h1>Hello, {view.account.name}</h1>
            <p className={styles.role}>Signed in as: {ROLES[view.account.role]}</p>
            <p className={styles.card}>
              Your account works. Your pages are still being built, so there is nothing else to use
              here yet.
            </p>
          </>
        )}
      </main>
    </div>
  );
}
