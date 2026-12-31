"use client";

import { useEffect, useRef } from "react";
import { useSession } from "@/lib/session";
import styles from "./privacy-notice.module.css";
import ui from "./ui.module.css";

/** Tells a student once, at their first sign-in, what faculty can see. */
export default function PrivacyNotice() {
  const { request } = useSession();
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const box = dialog.current;
    box?.showModal();
    return () => box?.close();
  }, []);

  function done() {
    dialog.current?.close();
    // If it cannot be saved, the notice simply comes back at the next visit
    request("/me", "PATCH", { notice_seen: true }).catch(() => {});
  }

  return (
    <dialog ref={dialog} className={styles.notice} aria-labelledby="privacy-notice">
      <h2 id="privacy-notice">What your teachers can see</h2>
      <h3>Teachers of a subject can see</h3>
      <ul>
        <li>Your exam marks and class quiz scores in that subject</li>
        <li>Your assignments, with the files you hand in</li>
        <li>Your attendance in that subject</li>
      </ul>
      <p>They use these to notice who may need help. Administrators can see these records too.</p>
      <h3>Only if you choose to share</h3>
      <ul>
        <li>Your practice quiz results, for a subject you choose to share with them</li>
      </ul>
      <h3>They cannot see</h3>
      <ul>
        <li>Your notes, the files you add to Notes, and your chat</li>
      </ul>
      <p className={ui.small}>You can read this again at the bottom of the Marks page.</p>
      <button type="button" autoFocus className={ui.primary} onClick={done}>
        Got it
      </button>
    </dialog>
  );
}
