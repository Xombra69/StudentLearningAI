"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import admin from "@/components/admin.module.css";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Notifications as Info } from "@/lib/api";
import { fromUtc } from "@/lib/dates";
import { useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import Push from "./push";

export default function Notifications() {
  const { request } = useSession();
  const { data, error, reload } = useLoad<Info>("/notifications");
  const told = useRef(0);

  // Seeing the list is reading it. The "New" labels stay until the page is opened again
  const newest = data?.unread ? data.items[0]?.id : undefined;
  useEffect(() => {
    if (!newest || newest <= told.current) return;
    told.current = newest;
    request("/notifications/read", "POST", { up_to: newest }).catch(() => {
      told.current = 0; // they stay unread, and the next visit tries again
    });
  }, [newest, request]);

  return (
    <>
      <h1 className={ui.title}>Notifications</h1>
      <p className={ui.lead}>Announcements, new assignments and class quizzes, and results you can see now.</p>
      {data === null ? (
        error ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">Loading your notifications…</p>
        )
      ) : data.items.length === 0 ? (
        <p className={ui.card}>There is nothing here yet.</p>
      ) : (
        <section className={ui.card} aria-label="Your notifications">
          <ul className={admin.list}>
            {data.items.map((item) => (
              <li key={item.id} className={admin.line}>
                <span className={admin.who}>
                  {item.link ? <Link href={item.link}>{item.title}</Link> : item.title}
                  <small>{[item.body, fromUtc(item.created_at)].filter(Boolean).join(" · ")}</small>
                </span>
                {!item.read && <span className={ui.badge}>New</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
      <Push />
    </>
  );
}
