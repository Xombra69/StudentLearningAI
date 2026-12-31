"use client";

import admin from "@/components/admin.module.css";
import HandInFiles from "@/components/hand-in-files";
import ui from "@/components/ui.module.css";
import type { StudentHandIn, TaughtAssignment } from "@/lib/api";
import { dayAndTime } from "@/lib/dates";
import { useRegister } from "@/lib/use-register";
import { RegisterForm } from "./register";
import styles from "./teaching.module.css";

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

type Props = { assignment: TaughtAssignment; onSaved: () => void };

export default function HandInsForm({ assignment, onSaved }: Props) {
  const register = useRegister<StudentHandIn, Edit>(
    `/teaching/assignments/${assignment.id}`, "hand-ins", toEdit, toEntry, onSaved,
  );
  const recorded = register.students.filter((s) => s.handed_in !== null).length;
  const open = register.students.filter((s) => register.editOf(s).handed_in === "");
  return (
    <RegisterForm register={register} recorded={recorded} what={`the results of ${assignment.title}`}>
      {open.length > 0 && (
        <div>
          <button
            type="button"
            className={ui.button}
            disabled={register.busy}
            onClick={() =>
              open.forEach((s) => register.edit(s.id, { ...register.editOf(s), handed_in: "yes" }))
            }
          >
            Set the {open.length} not recorded to handed in
          </button>
        </div>
      )}
      <ul className={admin.list} aria-label={`Hand-ins of ${assignment.title}`}>
        {register.students.map((student) => {
          const edit = register.editOf(student);
          return (
            <li key={student.id}>
              <div className={admin.line}>
                <span className={admin.who}>
                  {student.name}
                  {student.roll_number && <small>{student.roll_number}</small>}
                </span>
                <span className={styles.boxes}>
                  <select
                    value={edit.handed_in}
                    disabled={register.busy || !!student.files?.length}
                    aria-label={`Hand-in of ${student.name}`}
                    onChange={(event) => {
                      const handed_in = event.target.value as Edit["handed_in"];
                      register.edit(student.id, {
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
                  {assignment.max_marks !== null && (
                    <label>
                      <input
                        type="number"
                        min={0}
                        max={assignment.max_marks}
                        step={0.25}
                        value={edit.marks}
                        disabled={edit.handed_in !== "yes" || register.busy}
                        aria-label={`Marks of ${student.name}, out of ${assignment.max_marks}`}
                        onChange={(event) =>
                          register.edit(student.id, { ...edit, marks: event.target.value })
                        }
                      />{" "}
                      / {assignment.max_marks}
                    </label>
                  )}
                </span>
              </div>
              {student.files && student.files.length > 0 && (
                <>
                  {student.handed_in_at && (
                    <p className={ui.small}>Handed in on {dayAndTime(student.handed_in_at)}</p>
                  )}
                  <HandInFiles files={student.files} label={`Files of ${student.name}`} />
                </>
              )}
              {edit.handed_in !== "" && (
                <label className={`${ui.field} ${styles.feedback}`}>
                  Feedback (optional)
                  <input
                    value={edit.feedback}
                    maxLength={2000}
                    disabled={register.busy}
                    aria-label={`Feedback for ${student.name}`}
                    onChange={(event) =>
                      register.edit(student.id, { ...edit, feedback: event.target.value })
                    }
                  />
                </label>
              )}
            </li>
          );
        })}
      </ul>
    </RegisterForm>
  );
}
