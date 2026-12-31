"use client";

import { useState, type SyntheticEvent } from "react";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { MyCourse, Subject, SubjectDetail } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import styles from "./notes-page.module.css";

type Props = { subject: Subject; onChange: (subject: Subject) => void };

/** The student decides whether the faculty of a class see the practice results of a subject. */
export default function ShareForm({ subject, onChange }: Props) {
  const { request } = useSession();
  const courses = useLoad<MyCourse[]>("/my-courses");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function save(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const course = Number(new FormData(event.currentTarget).get("course")) || null;
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      const changed = await request<SubjectDetail>(`/subjects/${subject.id}`, "PATCH", {
        course_id: course,
      });
      onChange(changed);
      setMessage({
        ok: true,
        text: changed.course ? `Shared with the faculty of ${changed.course}.` : "Not shared with anybody.",
      });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  if (!courses.data) {
    return courses.error ? (
      <Problem text={courses.error} onRetry={courses.reload} />
    ) : (
      <p role="status">Loading your subjects…</p>
    );
  }
  if (courses.data.length === 0) {
    return <p>You have no class to share with yet. Register for a course first.</p>;
  }
  return (
    <form onSubmit={save} className={styles.form}>
      <p>
        If you choose a class, its faculty see your practice quiz results in this subject by topic,
        including earlier ones, and how many quizzes you took in the last 7 days. This can help them
        help you.
      </p>
      <p>
        They do not see your files, notes, chat, or the questions and answers of your quizzes. You can
        stop sharing at any time.
      </p>
      <label className={ui.field}>
        Share with
        <select key={subject.course_id} name="course" defaultValue={subject.course_id ?? ""}>
          <option value="">Nobody</option>
          {courses.data.map((course) => (
            <option key={course.id} value={course.id}>
              {[course.code, course.name, course.term].filter(Boolean).join(" · ")}
            </option>
          ))}
        </select>
      </label>
      <div className={ui.row}>
        <button type="submit" disabled={busy} className={ui.primary}>
          {busy ? "Saving…" : "Save"}
        </button>
      </div>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </form>
  );
}
