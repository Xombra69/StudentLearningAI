"use client";

import { useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import ui from "@/components/ui.module.css";
import type { TaughtAssignment, TaughtCourse } from "@/lib/api";
import { inputTime } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";

const STEPS = [
  { days: 1, name: "1 day" },
  { days: 3, name: "3 days" },
  { days: 7, name: "1 week" },
];

/** So many days after the deadline, or after today if that has passed, at the same time of day. */
function later(due: string, days: number) {
  const moment = new Date(due);
  const now = new Date();
  if (moment < now) moment.setFullYear(now.getFullYear(), now.getMonth(), now.getDate());
  moment.setDate(moment.getDate() + days);
  return inputTime(moment);
}

type Props = { assignment: TaughtAssignment; onChange: (course: TaughtCourse) => void };

export default function ExtendDeadline({ assignment, onChange }: Props) {
  const { request } = useSession();
  const [due, setDue] = useState(() => later(assignment.due_at, 1));
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function save(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      onChange(await request<TaughtCourse>(`/teaching/assignments/${assignment.id}/extend`, "POST", { due_at: due }));
      setDue(later(due, 1));
      setMessage({ ok: true, text: "The students have more time now, and get a notification." });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return (
    <form onSubmit={save} className={admin.form}>
      <fieldset className={ui.chips} disabled={busy}>
        <legend>Give them</legend>
        {STEPS.map(({ days, name }) => {
          const value = later(assignment.due_at, days);
          return (
            <label key={days}>
              <input type="radio" name="step" checked={due === value} onChange={() => setDue(value)} />
              {name} more
            </label>
          );
        })}
      </fieldset>
      <div className={ui.row}>
        <label className={ui.field}>
          New deadline (India time)
          <input type="datetime-local" required value={due} disabled={busy} onChange={(event) => setDue(event.target.value)} />
        </label>
        <button type="submit" disabled={busy} className={ui.primary}>
          {busy ? "Saving…" : "Extend"}
        </button>
      </div>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </form>
  );
}
