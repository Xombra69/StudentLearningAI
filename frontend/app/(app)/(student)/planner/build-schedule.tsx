"use client";

import { useState, type SyntheticEvent } from "react";
import ui from "@/components/ui.module.css";
import type { Schedule, Task } from "@/lib/api";
import type { useJob } from "@/lib/use-job";
import styles from "./planner.module.css";

type Props = {
  tasks: Task[];
  names: Map<number, string>;
  job: ReturnType<typeof useJob<Schedule>>;
};

export default function BuildSchedule({ tasks, names, job }: Props) {
  // Only what is left out is remembered, so a new task is included by itself
  const [leftOut, setLeftOut] = useState<number[]>([]);
  const [error, setError] = useState("");
  const chosen = tasks.filter((task) => !leftOut.includes(task.id)).map((task) => task.id);

  if (tasks.length === 0) return null;

  function toggle(id: number) {
    setLeftOut((old) => (old.includes(id) ? old.filter((other) => other !== id) : [...old, id]));
  }

  function build(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    if (chosen.length === 0) return setError("Choose at least one task.");
    setError("");
    const start = new FormData(event.currentTarget).get("start");
    job.start("/schedule", { task_ids: chosen, start_time: start }, "PUT");
  }

  return (
    <section className={ui.card} aria-label="Build your schedule">
      <h2>Build your schedule</h2>
      <form onSubmit={build} className={styles.form}>
        <fieldset className={styles.choices} disabled={job.working}>
          <legend>Tasks to schedule. Tasks you leave out keep their sessions.</legend>
          {tasks.map((task) => (
            <label key={task.id}>
              <input
                type="checkbox"
                checked={!leftOut.includes(task.id)}
                onChange={() => toggle(task.id)}
              />
              <span>
                {task.title}
                {task.subject_id !== null &&
                  names.has(task.subject_id) &&
                  ` (${names.get(task.subject_id)})`}
              </span>
            </label>
          ))}
        </fieldset>
        <div className={ui.row}>
          <label className={ui.field}>
            Start studying at
            <input name="start" type="time" required defaultValue="18:00" />
          </label>
          <button type="submit" disabled={job.working} className={ui.primary}>
            {job.working ? "Planning…" : "Build or update schedule"}
          </button>
        </div>
        <p role="alert" className={ui.problem}>
          {error || job.error}
        </p>
        <div role="status">
          {job.working && (
            <p className={ui.small}>Planning your sessions and choosing a topic for each…</p>
          )}
          {job.result && <p className={ui.success}>Your schedule is ready.</p>}
          {job.result?.unscheduled.map((task) => (
            <p key={task.title} className={ui.problem}>
              {task.title}: {task.minutes} minutes don&apos;t fit before the deadline. Start
              earlier, raise your daily limit or reduce the work.
            </p>
          ))}
        </div>
      </form>
    </section>
  );
}
