"use client";

import { useRouter } from "next/navigation";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import HandInFiles from "@/components/hand-in-files";
import { Row, Rows } from "@/components/row";
import ui from "@/components/ui.module.css";
import type { StudentHandIn, TaughtAssignment } from "@/lib/api";
import { dayAndTime, plural } from "@/lib/dates";
import { mayLeave, useUnsaved } from "@/lib/unsaved";
import { useRegister } from "@/lib/use-register";
import { RegisterForm } from "./register";

type Edit = { handed_in: "" | "yes" | "no"; marks: string; feedback: string };

const toEdit = (s: StudentHandIn): Edit => ({
  handed_in: s.handed_in === null ? "" : s.handed_in ? "yes" : "no",
  marks: s.marks === null ? "" : String(s.marks),
  feedback: s.feedback,
});
const toEntry = (edit: Edit) => ({
  handed_in: edit.handed_in === "" ? null : edit.handed_in === "yes",
  marks: edit.marks === "" ? null : Number(edit.marks),
  feedback: edit.feedback.trim(),
});

type Props = {
  assignment: TaughtAssignment;
  href: string; // the page of the assignment
  studentId: number;
  onSaved: () => void;
};

function State({ student, max }: { student: StudentHandIn; max: number | null }) {
  if (student.handed_in === null) return <span className={ui.badge}>Nothing yet</span>;
  if (!student.handed_in) return <span className={`${ui.badge} ${ui.bad}`}>Not handed in</span>;
  if (student.marks !== null) return <strong>{student.marks} / {max}</strong>;
  if (max === null && student.feedback) return <span className={`${ui.badge} ${ui.good}`}>Remarks added</span>;
  return <span className={`${ui.badge} ${ui.good}`}>{max === null ? "Handed in" : "Handed in, to grade"}</span>;
}

/** The work of every student, or of one of them with marks and remarks. */
export default function HandIns({ assignment, href, studentId, onSaved }: Props) {
  const router = useRouter();
  const register = useRegister<StudentHandIn, Edit>(
    `/teaching/assignments/${assignment.id}`, "hand-ins", toEdit, toEntry, onSaved,
  );
  const { students, busy, changed, message } = register;
  const place = students.findIndex((s) => s.id === studentId);
  useUnsaved(studentId > 0 && changed > 0);

  if (studentId) {
    const student = students[place];
    if (!student) {
      return (
        <p role="status">
          {register.error || (register.loaded ? "This student is no longer here." : "Loading the work…")}
        </p>
      );
    }
    const edit = register.editOf(student);
    const files = student.files ?? [];
    const next = students[place + 1];
    const change = (part: Partial<Edit>) => register.edit(student.id, { ...edit, ...part });
    return (
      <>
        <h1 className={ui.title}>{student.name}</h1>
        <p className={ui.lead}>
          {[
            student.roll_number,
            assignment.title,
            student.handed_in_at && `handed in on ${dayAndTime(student.handed_in_at)}`,
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
        <section className={ui.card} aria-label="Handed-in work">
          <h2>Work</h2>
          {files.length > 0 ? (
            <HandInFiles files={files} label={`Files of ${student.name}`} />
          ) : (
            <p className={ui.small}>No files here. If they gave you the work on paper, record it below.</p>
          )}
        </section>
        <section className={ui.card} aria-label="Grade">
          <h2>Grade</h2>
          <form
            className={`${admin.form} ${admin.space}`}
            onSubmit={(event) => {
              event.preventDefault();
              register.save();
            }}
          >
            {files.length === 0 && (
              <label className={ui.field}>
                Hand-in
                <select
                  value={edit.handed_in}
                  disabled={busy}
                  onChange={(event) => {
                    const handed_in = event.target.value as Edit["handed_in"];
                    change({
                      handed_in,
                      marks: handed_in === "yes" ? edit.marks : "",
                      feedback: handed_in === "" ? "" : edit.feedback,
                    });
                  }}
                >
                  <option value="">Not recorded</option>
                  <option value="yes">Handed in</option>
                  <option value="no">Not handed in</option>
                </select>
              </label>
            )}
            {assignment.max_marks !== null && (
              <label className={ui.field}>
                Marks out of {assignment.max_marks}
                <input
                  type="number"
                  min={0}
                  max={assignment.max_marks}
                  step={0.25}
                  value={edit.marks}
                  disabled={edit.handed_in !== "yes" || busy}
                  onChange={(event) => change({ marks: event.target.value })}
                />
              </label>
            )}
            <label className={ui.field}>
              Remarks (optional)
              <textarea
                rows={4}
                maxLength={2000}
                value={edit.feedback}
                disabled={edit.handed_in === "" || busy}
                onChange={(event) => change({ feedback: event.target.value })}
              />
            </label>
            <p className={ui.small}>
              {student.published
                ? "The student already sees this result, and any change as soon as you save."
                : "The student sees this only after you publish the results on the assignment's page."}
            </p>
            <div className={ui.row}>
              <button type="submit" className={ui.primary} disabled={busy || changed === 0}>
                {busy ? "Saving…" : changed > 0 ? "Save" : "Nothing to save"}
              </button>
              {next && (
                <button
                  type="button"
                  className={ui.button}
                  disabled={busy}
                  onClick={() => mayLeave() && router.push(`${href}&student=${next.id}`)}
                >
                  Next student
                </button>
              )}
            </div>
            <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
              {message.text}
            </p>
          </form>
        </section>
      </>
    );
  }

  const open = students.filter((s) => s.handed_in === null);
  const recorded = students.filter((s) => s.handed_in !== null).length;
  return (
    <RegisterForm register={register} recorded={recorded} what={`the results of ${assignment.title}`} rows>
      <Rows label={`Work for ${assignment.title}`}>
        {students.map((student) => (
          <Row
            key={student.id}
            href={`${href}&student=${student.id}`}
            name={student.name}
            about={[student.roll_number, student.files?.length ? plural(student.files.length, "file") : ""]
              .filter(Boolean)
              .join(" · ")}
          >
            <State student={student} max={assignment.max_marks} />
          </Row>
        ))}
      </Rows>
      {open.length > 0 && (
        <Confirm
          key={open.length}
          label="Work was handed in on paper"
          question={`Record the ${plural(open.length, "student")} with nothing yet as handed in? You can change each one later.`}
          yes="Record as handed in"
          busy={busy}
          onYes={() => register.saveAll(open, { handed_in: "yes", marks: "", feedback: "" })}
        />
      )}
    </RegisterForm>
  );
}
