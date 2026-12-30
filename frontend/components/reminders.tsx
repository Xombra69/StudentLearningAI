"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef } from "react";
import type { Notifications, Today } from "@/lib/api";
import { plural } from "@/lib/dates";
import { keepPush } from "@/lib/push";
import { CHANGED, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import Dropdown from "./dropdown";
import styles from "./reminders.module.css";

/** What needs attention, on every page. Checked every minute and after every change. */
export default function Reminders({ path }: { path: string }) {
  const { data, reload: reloadToday } = useLoad<Today>("/today", 60);
  const { data: news, reload: reloadNews } = useLoad<Notifications>("/notifications", 60);
  const reload = useCallback(() => {
    reloadToday();
    reloadNews();
  }, [reloadToday, reloadNews]);
  const { account, request } = useSession();

  useEffect(() => {
    window.addEventListener(CHANGED, reload);
    return () => window.removeEventListener(CHANGED, reload);
  }, [reload]);

  useEffect(() => {
    // Not important enough to disturb anyone. The next visit tries again
    keepPush(account.id, request).catch(() => {});
  }, [account.id, request]);

  // Opening another page checks again
  const shownOn = useRef(path);
  useEffect(() => {
    if (shownOn.current === path) return;
    shownOn.current = path;
    reload();
  }, [path, reload]);

  const reminders = data?.reminders ?? [];
  const unread = news?.unread ?? 0;
  const count = reminders.length + unread;
  return (
    <Dropdown
      path={path}
      buttonClass={count > 0 ? `${styles.button} ${styles.some}` : styles.button}
      button={count > 0 ? `Reminders (${count})` : data ? "No reminders" : "Reminders"}
    >
      {unread > 0 && (
        <Link className={styles.link} href="/notifications">
          {plural(unread, "new notification")}: {news?.items[0].title}
        </Link>
      )}
      {reminders.length > 0 ? (
        <ul className={styles.list}>
          {reminders.map((reminder) => (
            <li key={reminder}>{reminder}</li>
          ))}
        </ul>
      ) : unread > 0 ? null : (
        <p>{data ? "Nothing needs your attention now." : "Checking…"}</p>
      )}
      <Link className={styles.link} href="/planner">Open Planner</Link>
      {unread === 0 && <Link className={styles.link} href="/notifications">All notifications</Link>}
    </Dropdown>
  );
}
