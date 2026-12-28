"use client";

import { useState } from "react";
import Confirm from "@/components/confirm";
import ui from "@/components/ui.module.css";
import type { Task } from "@/lib/api";
import { dateOf, plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import styles from "./planner.module.css";

function DueBadge({ due }: { due: Task["due"] }) {
  const text = {
    overdue: `Overdue by ${plural(-due.days, "day")}`,
    today: "Due today",
    soon: `Due in ${plural(due.days, "day")}`,
    later: `Due in ${plural(due.days, "day")}`,
  }[due.state];
  const urgent = due.state === "overdue" || due.state === "today";
  return <span className={`${ui.badge} ${urgent ? ui.bad : ""}`}>{text}</span>;
}

type Props = { tasks: Task[]; names: Map<number, string>; onChange: () => void };

function TaskRow({ task, names, onChange }: Omit<Props, "tasks"> & { task: Task }) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const subject = task.subject_id && names.get(task.subject_id);

  async function finish() {
    setBusy(true);
    setError("");
    try {
      await request(`/tasks/${task.id}/done`, "POST");
      onChange();
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  return (
    <li>
      <div className={styles.what}>
        <strong>{task.title}</strong> <DueBadge due={task.due} />
        <p className={ui.small}>
          {subject && `${subject}. `}
          {dateOf(task.deadline)}, {task.remaining} minutes left
        </p>
        <p role="alert" className={ui.problem}>
          {error}
        </p>
      </div>
      <Confirm
        label="Finish task"
        question={`Mark "${task.title}" as finished? Its remaining sessions are removed.`}
        yes="Finish"
        busy={busy}
        onYes={finish}
      />
    </li>
  );
}

export default function Tasks({ tasks, names, onChange }: Props) {
  if (tasks.length === 0) return null;
  return (
    <section className={ui.card} aria-label="Your tasks">
      <h2>Your tasks</h2>
      <ul className={styles.list}>
        {tasks.map((task) => (
          <TaskRow key={task.id} task={task} names={names} onChange={onChange} />
        ))}
      </ul>
    </section>
  );
}
