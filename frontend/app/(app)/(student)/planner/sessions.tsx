"use client";

import Link from "next/link";
import { useState } from "react";
import ui from "@/components/ui.module.css";
import type { StudySession } from "@/lib/api";
import { dayName, plural, timeOf } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import styles from "./planner.module.css";

const DAYS_SHOWN = 7;

type Props = { sessions: StudySession[]; names: Map<number, string>; onChange: () => void };

function SessionRow({ session, names, onChange }: Omit<Props, "sessions"> & { session: StudySession }) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const subject = session.subject_id && names.get(session.subject_id);
  const what = `${session.topic ?? session.title} at ${timeOf(session.start_time)}`;

  async function finish() {
    setBusy(true);
    setError("");
    try {
      await request(`/sessions/${session.id}/done`, "POST");
      onChange();
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  return (
    <li>
      <div className={styles.what}>
        <strong>{timeOf(session.start_time)}</strong> {session.topic ?? session.title}
        <p className={ui.small}>
          {session.topic && `${session.title}. `}
          {subject && `${subject}. `}
          {session.minutes} minutes
        </p>
        <p role="alert" className={ui.problem}>
          {error}
        </p>
      </div>
      {session.state === "missed" ? (
        <span className={`${ui.badge} ${ui.bad}`}>Missed</span>
      ) : (
        <div className={styles.buttons}>
          <Link
            href={`/study?session=${session.id}`}
            aria-label={`Study ${what}`}
            className={ui.button}
          >
            Study
          </Link>
          <button
            type="button"
            disabled={busy}
            onClick={finish}
            aria-label={`Mark done: ${what}`}
            className={ui.button}
          >
            Mark done
          </button>
        </div>
      )}
    </li>
  );
}

export default function Sessions({ sessions, names, onChange }: Props) {
  const [all, setAll] = useState(false);
  const days = new Map<string, StudySession[]>();
  for (const session of sessions) {
    const day = session.start_time.slice(0, 10);
    days.set(day, [...(days.get(day) ?? []), session]);
  }
  const missed = sessions.filter((session) => session.state === "missed").length;
  const shown = all ? [...days] : [...days].slice(0, DAYS_SHOWN);

  return (
    <section className={ui.card} aria-label="Planned sessions">
      <h2>Planned sessions</h2>
      {sessions.length === 0 && (
        <p className={ui.small}>None yet. Add a task, then build your schedule.</p>
      )}
      {missed > 0 && (
        <p className={ui.problem}>
          You missed {plural(missed, "session")}. Update your schedule above to move{" "}
          {missed === 1 ? "it" : "them"} to a new time.
        </p>
      )}
      {shown.map(([day, daySessions]) => (
        <div key={day} className={styles.day}>
          <h3>{dayName(daySessions[0].start_time)}</h3>
          <ul className={styles.list}>
            {daySessions.map((session) => (
              <SessionRow key={session.id} session={session} names={names} onChange={onChange} />
            ))}
          </ul>
        </div>
      ))}
      {days.size > DAYS_SHOWN && (
        <button type="button" onClick={() => setAll(!all)} className={ui.button}>
          {all ? "Show fewer days" : `Show all ${days.size} days`}
        </button>
      )}
    </section>
  );
}
