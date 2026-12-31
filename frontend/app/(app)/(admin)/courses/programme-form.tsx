"use client";

import { useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import ui from "@/components/ui.module.css";
import type { Programme } from "@/lib/api";
import { explain } from "@/lib/session";

type Values = Pick<Programme, "name" | "open">;
type Props = { programme?: Values; button: string; done: string; onSave: (values: Values) => Promise<void> };

/** For a new course that students register for, or for changing the one that is given. */
export default function ProgrammeForm({ programme, button, done, onSave }: Props) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function save(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      await onSave({ name: String(data.get("name")).trim(), open: data.get("open") !== "no" });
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
          Course name, such as BTech CSE Semester 3
          <input name="name" required maxLength={100} defaultValue={programme?.name} autoComplete="off" />
        </label>
        {programme && (
          <label className={ui.field}>
            Registration
            <select name="open" defaultValue={programme.open ? "yes" : "no"}>
              <option value="yes">Open: students can register</option>
              <option value="no">Closed</option>
            </select>
          </label>
        )}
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
