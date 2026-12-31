"use client";

import { useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import FilePicker from "@/components/file-picker";
import { Row, Rows } from "@/components/row";
import Section from "@/components/section";
import ui from "@/components/ui.module.css";
import type { TaughtAssignment, TaughtCourse } from "@/lib/api";
import { dayAndTime } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { Recorded } from "./register";

export const aboutAssignment = (assignment: TaughtAssignment) =>
  `Due ${dayAndTime(assignment.due_at)}${assignment.max_marks === null ? "" : ` · out of ${assignment.max_marks}`}`;

type Props = { course: TaughtCourse; onChange: (course: TaughtCourse) => void };

type FormProps = Props & { assignment?: TaughtAssignment; onDeleted?: () => void };

/** For a new assignment, or for changing the one that is given. */
export function AssignmentForm({ course, assignment, onChange, onDeleted }: FormProps) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });
  const [files, setFiles] = useState<File[]>([]);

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
    const values = {
      title: String(data.get("title")).trim(),
      instructions: String(data.get("instructions")).trim(),
      due_at: String(data.get("due")),
      max_marks: data.get("max") ? Number(data.get("max")) : null,
    };
    if (assignment) {
      await send(`/teaching/assignments/${assignment.id}`, "PUT", values);
      return;
    }
    const path = `/teaching/courses/${course.id}/assignments`;
    const upload = new FormData();
    for (const [name, value] of Object.entries(values)) if (value) upload.append(name, String(value));
    for (const file of files) upload.append("files", file);
    if (await send(files.length ? `${path}/upload` : path, "POST", files.length ? upload : values)) {
      form.reset();
      setFiles([]);
    }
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
        {!assignment && (
          <FilePicker label="Question files (optional)" files={files} disabled={busy} onChange={setFiles} />
        )}
        <div className={ui.row}>
          <button type="submit" disabled={busy} className={assignment ? ui.button : ui.primary}>
            {assignment ? "Save assignment" : busy ? "Adding…" : "Add assignment"}
          </button>
        </div>
      </form>
      {assignment && (
        <Confirm
          label="Delete assignment"
          question={`Delete ${assignment.title}? This works only while no hand-ins are recorded.`}
          yes="Delete"
          busy={busy}
          onYes={async () => {
            if (await send(`/teaching/assignments/${assignment.id}`, "DELETE")) onDeleted?.();
          }}
        />
      )}
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </div>
  );
}

export default function Assignments({ course, onChange }: Props) {
  return (
    <>
      <p className={ui.small}>
        Students see an assignment as soon as you add it. They hand in their files here, or give you
        the work on paper.
      </p>
      <Rows>
        {course.assignments.map((assignment) => (
          <Row
            key={assignment.id}
            href={`/assignments?course=${course.id}&id=${assignment.id}`}
            name={assignment.title}
            about={aboutAssignment(assignment)}
          >
            <Recorded item={assignment} students={course.students} />
          </Row>
        ))}
      </Rows>
      <Section keep title="New assignment">
        <AssignmentForm course={course} onChange={onChange} />
      </Section>
    </>
  );
}
