"use client";

import { useEffect, useState } from "react";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { AttendanceDay } from "@/lib/api";
import { attendancePercent, dateOf, plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useUnsaved } from "@/lib/unsaved";
import { useLoad } from "@/lib/use-load";
import styles from "../teaching/teaching.module.css";

type Props = { courseId: number; day: string; onDays: (days: string[]) => void };

/** Who was in class on one day. On a new day everyone starts as present. */
export default function DayForm({ courseId, day, onDays }: Props) {
  const { request } = useSession();
  const url = `/teaching/courses/${courseId}/attendance`;
  const { data, error, reload, update } = useLoad<AttendanceDay>(`${url}?day=${day}`);
  const [edits, setEdits] = useState<Record<number, boolean>>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  useUnsaved(Object.keys(edits).length > 0);

  useEffect(() => {
    if (data) onDays(data.days);
  }, [data, onDays]);

  if (!data) {
    return error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading the students…</p>;
  }
  if (data.students.length === 0) {
    return <p>This subject has no students yet. An administrator adds them.</p>;
  }

  // Someone who joined after a saved day has nothing recorded for it, and must not become present
  const rows = data.students.map((student) => ({
    ...student,
    now: edits[student.id] ?? student.present ?? (data.saved ? null : true),
  }));
  const changed = rows.filter((row) => row.now !== row.present);
  const absent = rows.filter((row) => row.now === false).length;

  async function send(method: string, path: string, body: object | undefined, done: string) {
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      const saved = await request<AttendanceDay>(path, method, body);
      update(() => saved);
      setEdits({});
      setMessage({ ok: true, text: done });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return (
    <form
      className={admin.form}
      onSubmit={(event) => {
        event.preventDefault();
        const entries = changed.map((row) => ({ student_id: row.id, present: row.now }));
        send("PUT", url, { day, entries }, "Saved. Students can see it now.");
      }}
    >
      <p>
        <strong>{dateOf(day)}</strong>:{" "}
        {data.saved ? "saved" : "not saved yet"}, {absent === 0 ? "nobody absent" : `${absent} absent`}
      </p>
      <ul className={admin.list} aria-label={`Students on ${dateOf(day)}`}>
        {rows.map((row) => {
          const percent = attendancePercent(row);
          return (
            <li key={row.id} className={admin.line}>
              <span className={admin.who}>
                {row.name}
                <small>
                  {[row.roll_number, percent !== null && `${percent}% of ${plural(row.held, "class", "classes")}`]
                    .filter(Boolean)
                    .join(" · ")}
                </small>
              </span>
              <span className={styles.boxes}>
                {row.now === null ? (
                  <>
                    Not recorded
                    <button
                      type="button"
                      className={ui.button}
                      disabled={busy}
                      aria-label={`Record ${row.name} on this day`}
                      onClick={() => setEdits({ ...edits, [row.id]: true })}
                    >
                      Record
                    </button>
                  </>
                ) : (
                  <label>
                    <input
                      type="checkbox"
                      checked={!row.now}
                      disabled={busy}
                      aria-label={`${row.name} was absent`}
                      onChange={(event) => setEdits({ ...edits, [row.id]: !event.target.checked })}
                    />{" "}
                    Absent
                  </label>
                )}
              </span>
            </li>
          );
        })}
      </ul>
      <div className={ui.row}>
        <button type="submit" className={ui.primary} disabled={busy || changed.length === 0}>
          {busy ? "Saving…" : changed.length === 0 ? "Nothing to save" : data.saved ? "Save changes" : "Save attendance"}
        </button>
        {data.saved && changed.length === 0 && (
          <Confirm
            label="No class on this day"
            question={`Remove the attendance of ${dateOf(day)}? It stops counting for every student.`}
            yes="Remove"
            busy={busy}
            onYes={() => send("DELETE", `${url}?day=${day}`, undefined, "Removed.")}
          />
        )}
      </div>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </form>
  );
}
