"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import type { Notifications as News } from "@/lib/api";
import { keepPush } from "@/lib/push";
import { CHANGED, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import styles from "./notifications.module.css";

/** What is new, on every page. Checked every minute and after every change. */
export default function Notifications({ path }: { path: string }) {
  const { data, reload } = useLoad<News>("/notifications", 60);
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

  const unread = data?.unread ?? 0;
  return (
    <Link href="/notifications" className={unread > 0 ? `${styles.button} ${styles.some}` : styles.button}>
      {unread > 0 ? `Notifications (${unread})` : "Notifications"}
    </Link>
  );
}
