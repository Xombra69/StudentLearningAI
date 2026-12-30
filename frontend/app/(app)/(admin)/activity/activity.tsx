"use client";

import { useState } from "react";
import admin from "@/components/admin.module.css";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { ActivityLog } from "@/lib/api";
import { fromUtc } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";

const GROUPS = [
  { show: "all", name: "Everything" },
  { show: "corrections", name: "Corrected marks" },
  { show: "marks", name: "All marks" },
  { show: "exams", name: "Exams" },
  { show: "accounts", name: "Accounts" },
];

function Entries({ query }: { query: string }) {
  const { request } = useSession();
  const { data, error, reload, update } = useLoad<ActivityLog>(`/admin/activity?${query}`);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  if (!data) {
    return error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading the log…</p>;
  }

  async function older(last: number) {
    setBusy(true);
    setProblem("");
    try {
      const next = await request<ActivityLog>(`/admin/activity?${query}&before=${last}`);
      update((old) => {
        // The list may have started again at the newest entry while this was on its way
        if (old.entries.at(-1)?.id !== last) return old;
        return { more: next.more, entries: [...old.entries, ...next.entries] };
      });
    } catch (failure) {
      setProblem(explain(failure));
    }
    setBusy(false);
  }

  const last = data.entries.at(-1);
  if (!last) return <p role="status">Nothing was found.</p>;
  return (
    <>
      <ul className={admin.list} aria-label="Changes">
        {data.entries.map((entry) => (
          <li key={entry.id} className={admin.who}>
            {entry.changes.map((change) => (
              <div key={change}>{change}</div>
            ))}
            {entry.about && <small>{entry.about}</small>}
            <small>
              {entry.actor ? `By ${entry.actor}` : "By a setup script"} · {fromUtc(entry.created_at)}
            </small>
          </li>
        ))}
      </ul>
      {data.more && (
        <button type="button" className={ui.button} disabled={busy} onClick={() => older(last.id)}>
          {busy ? "Loading…" : "Show older"}
        </button>
      )}
      <p role="alert" className={ui.problem}>
        {problem}
      </p>
    </>
  );
}

export default function Activity() {
  const [show, setShow] = useState("all");
  const [search, setSearch] = useState("");
  const query = new URLSearchParams({ show, search }).toString();

  return (
    <>
      <h1 className={ui.title}>Activity</h1>
      <p className={ui.lead}>
        Who changed marks, exams and accounts. The database writes this list by itself, and nobody
        can change it in the app. Class quizzes are not in it, because their scores cannot be edited.
      </p>
      <section className={ui.card} aria-label="Activity log">
        <form
          className={ui.row}
          role="search"
          onSubmit={(event) => {
            event.preventDefault();
            setSearch(String(new FormData(event.currentTarget).get("search")).trim());
          }}
        >
          <label className={ui.field}>
            Search by person, roll number, exam or course code
            <input name="search" type="search" maxLength={100} />
          </label>
          <button type="submit" className={ui.button}>
            Search
          </button>
        </form>
        <fieldset className={ui.chips}>
          <legend>Show</legend>
          {GROUPS.map((group) => (
            <label key={group.show}>
              <input
                type="radio"
                name="show"
                checked={show === group.show}
                onChange={() => setShow(group.show)}
              />
              {group.name}
            </label>
          ))}
        </fieldset>
        <Entries key={query} query={query} />
      </section>
    </>
  );
}
