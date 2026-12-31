"use client";

import { useId, useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import { Row, Rows } from "@/components/row";
import ui from "@/components/ui.module.css";
import type { CourseDetail, Exam } from "@/lib/api";
import { dateOf } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";

const TYPES = ["Written", "Practical", "Internal"];

type Props = { course: CourseDetail; onChange: (course: CourseDetail) => void };

type FormProps = Props & { exam?: Exam; onDeleted?: () => void };

/** For a new exam, or for changing the one that is given. */
export function ExamForm({ course, exam, onChange, onDeleted }: FormProps) {
  const { request } = useSession();
  const list = useId();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function send(path: string, method: string, body?: object) {
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      onChange(await request<CourseDetail>(path, method, body));
      setMessage({ ok: true, text: exam ? "Saved." : "Added." });
      return true;
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function save(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const saved = await send(
      exam ? `/admin/exams/${exam.id}` : `/admin/courses/${course.id}/exams`,
      exam ? "PUT" : "POST",
      {
        name: String(data.get("name")).trim(),
        type: String(data.get("type")).trim(),
        max_marks: Number(data.get("max")),
        exam_date: data.get("date") || null,
      },
    );
    if (saved && !exam) form.reset();
  }

  return (
    <div className={admin.edit}>
      <form onSubmit={save} className={admin.form}>
        <div className={admin.fields}>
          <label className={ui.field}>
            Exam name, such as Mid 1
            <input name="name" required maxLength={100} defaultValue={exam?.name} autoComplete="off" />
          </label>
          <label className={ui.field}>
            Type
            <input name="type" required maxLength={50} defaultValue={exam?.type} list={list} autoComplete="off" />
          </label>
          <datalist id={list}>
            {[...new Set([...TYPES, ...course.exams.map((e) => e.type)])].map((type) => (
              <option key={type} value={type} />
            ))}
          </datalist>
          <label className={ui.field}>
            Maximum marks
            <input name="max" type="number" required min={0.5} max={1000} step={0.5} defaultValue={exam?.max_marks} />
          </label>
          <label className={ui.field}>
            Date (optional)
            <input name="date" type="date" defaultValue={exam?.exam_date ?? ""} />
          </label>
        </div>
        <div className={ui.row}>
          <button type="submit" disabled={busy} className={exam ? ui.button : ui.primary}>
            {exam ? "Save exam" : "Add exam"}
          </button>
        </div>
      </form>
      {exam && (
        <Confirm
          label="Delete exam"
          question={`Delete ${exam.name}? This works only while nobody has marks for it.`}
          yes="Delete"
          busy={busy}
          onYes={async () => {
            if (await send(`/admin/exams/${exam.id}`, "DELETE")) onDeleted?.();
          }}
        />
      )}
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </div>
  );
}

export default function Exams({ course, programmeId, onChange }: Props & { programmeId: number }) {
  return (
    <section className={ui.card} aria-label={`Exams of ${course.code}`}>
      <h2>Exams</h2>
      {course.exams.length === 0 && <p className={ui.small}>No exams yet.</p>}
      <Rows>
        {course.exams.map((exam) => (
          <Row
            key={exam.id}
            href={`/courses?${programmeId ? `id=${programmeId}&` : ""}subject=${course.id}&exam=${exam.id}`}
            name={exam.name}
            about={[exam.type, exam.exam_date && dateOf(exam.exam_date)].filter(Boolean).join(" · ")}
          >
            <span className={ui.badge}>Out of {exam.max_marks}</span>
          </Row>
        ))}
      </Rows>
      <h3 className={admin.part}>Add an exam</h3>
      <ExamForm course={course} onChange={onChange} />
    </section>
  );
}
