"use client";

import admin from "@/components/admin.module.css";
import ui from "@/components/ui.module.css";
import type { StudentMark, TaughtExam } from "@/lib/api";
import { useRegister } from "@/lib/use-register";
import { RegisterForm } from "./register";
import styles from "./teaching.module.css";

type Edit = { marks: string; absent: boolean };

const toEdit = (s: StudentMark): Edit => ({ marks: s.marks === null ? "" : String(s.marks), absent: s.absent });
const toEntry = (edit: Edit) => ({
  marks: edit.absent || edit.marks === "" ? null : Number(edit.marks),
  absent: edit.absent,
});

export default function MarksForm({ exam, onSaved }: { exam: TaughtExam; onSaved: () => void }) {
  const register = useRegister<StudentMark, Edit>(
    `/teaching/exams/${exam.id}`, "marks", toEdit, toEntry, onSaved,
  );
  const recorded = register.students.filter((s) => s.marks !== null || s.absent).length;
  return (
    <RegisterForm register={register} recorded={recorded} what={`the marks of ${exam.name}`}>
      <p className={ui.small}>
        Leave a box empty if you have not marked it yet. Tick Absent only if the student missed the
        exam.
      </p>
      <ul className={admin.list} aria-label={`Marks of ${exam.name}`}>
        {register.students.map((student) => {
          const edit = register.editOf(student);
          return (
            <li key={student.id} className={admin.line}>
              <span className={admin.who}>
                {student.name}
                {student.roll_number && <small>{student.roll_number}</small>}
              </span>
              <span className={styles.boxes}>
                <label>
                  <input
                    type="number"
                    min={0}
                    max={exam.max_marks}
                    step={0.25}
                    value={edit.marks}
                    disabled={edit.absent || register.busy}
                    aria-label={`Marks of ${student.name}, out of ${exam.max_marks}`}
                    onChange={(event) => register.edit(student.id, { ...edit, marks: event.target.value })}
                  />{" "}
                  / {exam.max_marks}
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={edit.absent}
                    disabled={register.busy}
                    aria-label={`${student.name} was absent`}
                    onChange={(event) =>
                      register.edit(student.id, { marks: "", absent: event.target.checked })
                    }
                  />{" "}
                  Absent
                </label>
              </span>
            </li>
          );
        })}
      </ul>
    </RegisterForm>
  );
}
