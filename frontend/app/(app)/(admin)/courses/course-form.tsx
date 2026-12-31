"use client";

import { useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import ui from "@/components/ui.module.css";
import type { Course } from "@/lib/api";
import { explain } from "@/lib/session";

export type CourseValues = Pick<Course, "code" | "name" | "term">;

type Props = {
  course?: Course;
  button: string;
  done: string;
  onSave: (values: CourseValues) => Promise<void>;
};

/** For a new subject, or for changing the one that is given. */
export default function CourseForm({ course, button, done, onSave }: Props) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function save(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const text = (name: string) => String(data.get(name)).trim();
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      await onSave({ code: text("code"), name: text("name"), term: text("term") });
      if (!course) form.reset();
      setMessage({ ok: true, text: done });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return (
    <form onSubmit={save} className={admin.form}>
      <div className={admin.fields}>
        <label className={ui.field}>
          Code, such as CS101
          <input name="code" required maxLength={30} defaultValue={course?.code} autoComplete="off" />
        </label>
        <label className={ui.field}>
          Name
          <input name="name" required maxLength={100} defaultValue={course?.name} autoComplete="off" />
        </label>
        <label className={ui.field}>
          Term, such as 2026-27 (optional)
          <input name="term" maxLength={50} defaultValue={course?.term} autoComplete="off" />
        </label>
      </div>
      <div className={ui.row}>
        <button type="submit" disabled={busy} className={ui.primary}>
          {busy ? "Saving…" : button}
        </button>
      </div>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </form>
  );
}
