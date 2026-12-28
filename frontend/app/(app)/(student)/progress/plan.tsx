import { DueBadge } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Progress } from "@/lib/api";
import { dayAndTime } from "@/lib/dates";
import styles from "./progress.module.css";

const STATES = {
  done: { name: "Done", colour: ui.good },
  missed: { name: "Missed", colour: ui.bad },
  planned: { name: "Planned", colour: "" },
};

export default function Plan({ progress }: { progress: Progress }) {
  return (
    <section className={ui.card} aria-label="Study plan">
      <h2>Study plan</h2>
      <p className={ui.small}>
        {progress.sessions_done} of {progress.sessions_total} planned sessions done
      </p>
      <ul className={styles.list}>
        {progress.plan.map((task) => (
          <li key={task.id}>
            <div className={styles.head}>
              <strong>{task.title}</strong>
              {task.finished ? (
                <span className={`${ui.badge} ${ui.good}`}>Done</span>
              ) : (
                task.due && <DueBadge due={task.due} />
              )}
            </div>
            <label className={styles.bar}>
              {task.done_minutes} of {task.minutes} minutes studied
              <progress value={task.fraction} max={1} />
            </label>
            {task.sessions.length > 0 && (
              <details>
                <summary>Sessions ({task.sessions.length})</summary>
                <ul className={styles.sessions}>
                  {task.sessions.map((session) => (
                    <li key={session.id}>
                      <span>
                        {dayAndTime(session.start_time)}, {session.minutes} minutes
                        {session.topic && `: ${session.topic}`}
                      </span>
                      <span className={`${ui.badge} ${STATES[session.state].colour}`}>
                        {STATES[session.state].name}
                      </span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
