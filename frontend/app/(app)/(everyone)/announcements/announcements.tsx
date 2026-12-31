"use client";

import { useState } from "react";
import Confirm from "@/components/confirm";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Announcement } from "@/lib/api";
import { fromUtc } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import styles from "./announcements.module.css";
import NewAnnouncement from "./new-announcement";

const LEAD = {
  student: "News from your college and your subjects.",
  faculty: "News from the college, and what you tell your subjects.",
  admin: "Tell the whole college or one subject something.",
};

function Item({ item, onRemoved }: { item: Announcement; onRemoved: () => void }) {
  const { account, request } = useSession();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const mayRemove = account.role === "admin" || (account.role === "faculty" && item.course_id !== null);

  async function remove() {
    setBusy(true);
    setProblem("");
    try {
      await request(`/announcements/${item.id}`, "DELETE");
      onRemoved();
    } catch (error) {
      setProblem(explain(error));
      setBusy(false);
    }
  }

  return (
    <article className={ui.card}>
      <h2>{item.title}</h2>
      <p className={styles.about}>
        {[item.course ?? "Whole college", item.author, fromUtc(item.created_at)].join(" · ")}
      </p>
      <p className={styles.body}>{item.body}</p>
      {mayRemove && (
        <Confirm
          label="Remove"
          question={`Remove "${item.title}"? Students will no longer see it.`}
          yes="Remove"
          busy={busy}
          onYes={remove}
        />
      )}
      {problem && (
        <p role="alert" className={ui.problem}>
          {problem}
        </p>
      )}
    </article>
  );
}

export default function Announcements() {
  const { account } = useSession();
  const { data, error, reload, update } = useLoad<Announcement[]>("/announcements");

  return (
    <>
      <h1 className={ui.title}>Announcements</h1>
      <p className={ui.lead}>{LEAD[account.role]}</p>
      {account.role !== "student" && <NewAnnouncement onPosted={(all) => update(() => all)} />}
      {data === null ? (
        error ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">Loading announcements…</p>
        )
      ) : data.length === 0 ? (
        <p className={ui.card}>There are no announcements yet.</p>
      ) : (
        data.map((item) => (
          <Item
            key={item.id}
            item={item}
            onRemoved={() => update((old) => old.filter((other) => other.id !== item.id))}
          />
        ))
      )}
    </>
  );
}
