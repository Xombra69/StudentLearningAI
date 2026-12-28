"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import type { Today } from "@/lib/api";
import { CHANGED } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import styles from "./reminders.module.css";

/** What needs attention, on every page. Checked every minute and after every change. */
export default function Reminders({ path }: { path: string }) {
  const { data, reload } = useLoad<Today>("/today", 60);
  const box = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    window.addEventListener(CHANGED, reload);
    return () => window.removeEventListener(CHANGED, reload);
  }, [reload]);

  function close() {
    if (box.current) box.current.open = false;
  }

  // Opening another page closes the list and checks again
  const shownOn = useRef(path);
  useEffect(() => {
    if (shownOn.current === path) return;
    shownOn.current = path;
    close();
    reload();
  }, [path, reload]);

  const reminders = data?.reminders ?? [];
  return (
    <details
      ref={box}
      className={styles.reminders}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !box.current?.open) return;
        close();
        box.current.querySelector("summary")?.focus();
      }}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) close();
      }}
    >
      <summary className={reminders.length > 0 ? styles.some : undefined}>
        {reminders.length > 0
          ? `Reminders (${reminders.length})`
          : data
            ? "No reminders"
            : "Reminders"}
      </summary>
      {/* Can hold the focus, so that a click inside does not close it */}
      <div tabIndex={-1}>
        {reminders.length > 0 ? (
          <ul>
            {reminders.map((reminder) => (
              <li key={reminder}>{reminder}</li>
            ))}
          </ul>
        ) : (
          <p>{data ? "Nothing needs your attention now." : "Checking…"}</p>
        )}
        <Link href="/planner">Open Planner</Link>
      </div>
    </details>
  );
}
