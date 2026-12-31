"use client";

import { useState, type SyntheticEvent } from "react";
import Confirm from "@/components/confirm";
import ui from "@/components/ui.module.css";
import type { Subject, SubjectDetail } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import styles from "./notes-page.module.css";

type Props = {
  subject: Subject;
  files: number;
  onChange: (subject: Subject) => void;
  onDeleted: () => void;
};

/** The exam date of a subject. One that the student made can also be renamed and deleted. */
export default function SubjectSettings({ subject, files, onChange, onDeleted }: Props) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      await work();
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  function save(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    run(async () => {
      onChange(
        await request<SubjectDetail>(`/subjects/${subject.id}`, "PATCH", {
          ...(!subject.enrolled && { name: String(data.get("name")).trim() }),
          exam_date: data.get("exam") || null,
        }),
      );
      setMessage({ ok: true, text: "Saved." });
    });
  }

  return (
    <div className={styles.form}>
      <form onSubmit={save} className={styles.form}>
        {!subject.enrolled && (
          <label className={ui.field}>
            Name
            <input name="name" defaultValue={subject.name} required maxLength={100} autoComplete="off" />
          </label>
        )}
        <label className={ui.field}>
          Exam date (optional)
          <input name="exam" type="date" defaultValue={subject.exam_date ?? ""} />
        </label>
        <div className={ui.row}>
          <button type="submit" disabled={busy} className={ui.primary}>
            Save
          </button>
        </div>
      </form>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
      {!subject.enrolled && (
        <Confirm
          label="Delete this subject"
          question={`Delete ${subject.name}${
            files ? ` and its ${plural(files, "file")}` : ""
          }? This can't be undone. Your saved notes and quiz history are kept.`}
          yes="Delete"
          busy={busy}
          onYes={() =>
            run(async () => {
              await request(`/subjects/${subject.id}`, "DELETE");
              onDeleted();
            })
          }
        />
      )}
    </div>
  );
}
