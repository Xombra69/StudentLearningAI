"use client";

import { useState, type SyntheticEvent } from "react";
import ui from "@/components/ui.module.css";
import type { Subject, Task } from "@/lib/api";
import { today } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import styles from "./planner.module.css";

type Props = { subjects: Subject[]; onAdded: () => void };

export default function AddTask({ subjects, onAdded }: Props) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function add(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const title = String(data.get("title")).trim();
    if (!title) return setMessage({ ok: false, text: "Enter a task name." });
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      await request<Task>("/tasks", "POST", {
        title,
        deadline: data.get("deadline"),
        minutes: Number(data.get("minutes")),
        subject_id: Number(data.get("subject")) || null,
      });
      form.reset();
      setMessage({ ok: true, text: "Task added. Now build your schedule below." });
      onAdded();
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return (
    <section className={ui.card} aria-label="Add a task">
      <h2>Add a task</h2>
      <form onSubmit={add} className={styles.form}>
        <label className={ui.field}>
          Task
          <input name="title" required maxLength={200} autoComplete="off" />
        </label>
        <div className={ui.row}>
          <label className={ui.field}>
            Subject
            <select name="subject">
              <option value="">No subject</option>
              {subjects.map((subject) => (
                <option key={subject.id} value={subject.id}>
                  {subject.name}
                </option>
              ))}
            </select>
          </label>
          <label className={ui.field}>
            Deadline
            <input name="deadline" type="date" required min={today()} defaultValue={today()} />
          </label>
          <label className={ui.field}>
            Minutes needed
            <input name="minutes" type="number" required min={10} max={600} defaultValue={60} />
          </label>
          <button type="submit" disabled={busy} className={ui.primary}>
            {busy ? "Adding…" : "Add task"}
          </button>
        </div>
        <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
          {message.text}
        </p>
      </form>
    </section>
  );
}
