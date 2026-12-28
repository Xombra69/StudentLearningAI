"use client";

import {
  browserLocalPersistence,
  browserSessionPersistence,
  onAuthStateChanged,
  sendPasswordResetEmail,
  setPersistence,
  signInWithEmailAndPassword,
} from "firebase/auth";
import { useRouter } from "next/navigation";
import { useLayoutEffect, useRef, useState, type SyntheticEvent } from "react";
import { wakeServer } from "@/lib/config";
import { auth } from "@/lib/firebase";
import styles from "./sign-in.module.css";

const PROBLEMS: Record<string, string> = {
  "auth/invalid-email": "That doesn't look like an email address.",
  "auth/missing-email": "Enter your email address.",
  "auth/user-disabled": "This account is switched off. Ask your administrator.",
  "auth/too-many-requests": "Too many tries. Wait a few minutes, then try again.",
  "auth/network-request-failed": "No connection. Check your internet and try again.",
};
// The same words for a wrong email and a wrong password, so nobody can find out who has an account
for (const code of ["invalid-credential", "wrong-password", "user-not-found"]) {
  PROBLEMS[`auth/${code}`] = "The email or password is wrong.";
}

function explain(error: unknown) {
  const code = (error as { code?: string }).code ?? "";
  return PROBLEMS[code] ?? "Something went wrong. Try again.";
}

type Message = { kind: "problem" | "done"; text: string };

export default function SignInForm() {
  const router = useRouter();
  const form = useRef<HTMLFormElement>(null);
  const [resetting, setResetting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  useLayoutEffect(() => {
    const element = form.current;
    wakeServer();
    // Also runs right after signing in
    const stop = onAuthStateChanged(auth(), (user) => {
      if (user) router.replace("/home");
    });
    return () => {
      stop();
      // Next.js keeps a page it has left, so nothing typed here may stay behind
      element?.reset();
      setResetting(false);
      setBusy(false);
      setMessage(null);
    };
  }, [router]);

  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const email = String(data.get("email")).trim();
    setBusy(true);
    setMessage(null);
    try {
      if (resetting) {
        await sendPasswordResetEmail(auth(), email).catch((error) => {
          if (error.code !== "auth/user-not-found") throw error;
        });
        setMessage({
          kind: "done",
          text: "If that address has an account, a link is on its way. Check your spam folder too.",
        });
      } else {
        await setPersistence(
          auth(),
          data.get("stay") ? browserLocalPersistence : browserSessionPersistence,
        );
        await signInWithEmailAndPassword(auth(), email, String(data.get("password")));
        return; // stays busy until the next page opens
      }
    } catch (error) {
      setMessage({ kind: "problem", text: explain(error) });
    }
    setBusy(false);
  }

  function switchMode() {
    setResetting(!resetting);
    setMessage(null);
  }

  return (
    // "post" keeps a password out of the address bar if someone submits before the page is ready
    <form ref={form} method="post" onSubmit={submit} className={styles.form}>
      {resetting && (
        <p className={styles.hint}>Enter your email address to get a link for a new password.</p>
      )}
      <label>
        Email
        <input name="email" type="email" autoComplete="username" required maxLength={254} />
      </label>
      {!resetting && (
        <>
          <label>
            Password
            <input name="password" type="password" autoComplete="current-password" required />
          </label>
          <label className={styles.check}>
            <input name="stay" type="checkbox" />
            <span>
              Keep me signed in
              <small>Leave this off on a shared computer.</small>
            </span>
          </label>
        </>
      )}
      <p role="alert" className={styles.problem}>
        {message?.kind === "problem" && message.text}
      </p>
      <p role="status" className={styles.done}>
        {message?.kind === "done" && message.text}
      </p>
      <button type="submit" disabled={busy} className={styles.main}>
        {busy ? "Please wait…" : resetting ? "Email me a link" : "Sign in"}
      </button>
      <button type="button" disabled={busy} onClick={switchMode} className={styles.plain}>
        {resetting ? "Back to sign in" : "Forgot your password?"}
      </button>
      <p className={styles.hint}>
        Accounts are created by your administrator. Ask them if you need one.
      </p>
    </form>
  );
}
