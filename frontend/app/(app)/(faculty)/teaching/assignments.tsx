"use client";

import { useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import Section from "@/components/section";
import ui from "@/components/ui.module.css";
import type { TaughtAssignment, TaughtCourse } from "@/lib/api";
import { dayAndTime } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import HandInsForm from "./hand-ins-form";
import { Recorded } from "./register";

type Props = { course: TaughtCourse; onChange: (course: TaughtCourse) => void };

/** For a new assignment, or for changing the one that is given. */
function AssignmentForm({ course, assignment, onChange }: Props & { assignment?: TaughtAssignment }) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function send(path: string, method: string, body?: object) {
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      onChange(await request<TaughtCourse>(path, method, body));
      setMessage({ ok: true, text: assignment ? "Saved." : "Added. Students can see it now." });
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
      assignment ? `/teaching/assignments/${assignment.id}` : `/teaching/courses/${course.id}/assignments`,
      assignment ? "PUT" : "POST",
      {
        title: String(data.get("title")).trim(),
        instructions: String(data.get("instructions")).trim(),
        due_at: data.get("due"),
        max_marks: data.get("max") ? Number(data.get("max")) : null,
      },
    );
    if (saved && !assignment) form.reset();
  }

  return (
    <div className={admin.edit}>
      <form onSubmit={save} className={admin.form}>
        <div className={admin.fields}>
          <label className={ui.field}>
            Title
            <input name="title" required maxLength={200} defaultValue={assignment?.title} autoComplete="off" />
          </label>
          <label className={ui.field}>
            Hand in by (India time)
            <input name="due" type="datetime-local" required defaultValue={assignment?.due_at.slice(0, 16)} />
          </label>
          <label className={ui.field}>
            Maximum marks (optional)
            <input name="max" type="number" min={0.5} max={1000} step={0.5} defaultValue={assignment?.max_marks ?? ""} />
          </label>
        </div>
        <label className={ui.field}>
          Instructions (optional)
          <textarea name="instructions" rows={3} maxLength={5000} defaultValue={assignment?.instructions} />
        </label>
        <div className={ui.row}>
          <button type="submit" disabled={busy} className={assignment ? ui.button : ui.primary}>
            {assignment ? "Save assignment" : "Add assignment"}
          </button>
        </div>
      </form>
      {assignment && (
        <Confirm
          label="Delete assignment"
          question={`Delete ${assignment.title}? This works only while no hand-ins are recorded.`}
          yes="Delete"
          busy={busy}
          onYes={() => send(`/teaching/assignments/${assignment.id}`, "DELETE")}
        />
      )}
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </div>
  );
}

export default function Assignments({ course, onChange, onSaved }: Props & { onSaved: () => void }) {
  return (
    <>
      <p className={ui.small}>
        Students see an assignment as soon as you add it. They hand their work in to you as usual, and
        you record it here.
      </p>
      <ul className={admin.list}>
        {course.assignments.map((assignment) => (
          <li key={assignment.id}>
            <div className={admin.line}>
              <span className={admin.who}>
                {assignment.title}
                <small>
                  Due {dayAndTime(assignment.due_at)}
                  {assignment.max_marks !== null && ` · out of ${assignment.max_marks}`}
                </small>
              </span>
              <Recorded item={assignment} students={course.students} />
            </div>
            <Section title={`Hand-ins of ${assignment.title}`}>
              {/* A new maximum changes which boxes are shown */}
              <HandInsForm key={assignment.max_marks} assignment={assignment} onSaved={onSaved} />
            </Section>
            <Section title={`Change ${assignment.title}`}>
              <AssignmentForm course={course} assignment={assignment} onChange={onChange} />
            </Section>
          </li>
        ))}
      </ul>
      <h3 className={admin.part}>New assignment</h3>
      <AssignmentForm course={course} onChange={onChange} />
    </>
  );
}
