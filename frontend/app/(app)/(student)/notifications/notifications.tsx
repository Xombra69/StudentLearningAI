"use client";

import { useEffect, useRef } from "react";
import { Row, Rows } from "@/components/row";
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
          <Rows>
            {data.items.map((item) => (
              <Row
                key={item.id}
                href={item.link ?? "/dashboard"}
                name={item.title}
                about={[item.body, fromUtc(item.created_at)].filter(Boolean).join(" · ")}
              >
                {!item.read && <span className={ui.badge}>New</span>}
              </Row>
            ))}
          </Rows>
        </section>
      )}
      <Push />
    </>
  );
}
