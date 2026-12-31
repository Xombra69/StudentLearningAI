"use client";

import { useRouter } from "next/navigation";
import Confirm from "@/components/confirm";
import { Row, Rows } from "@/components/row";
import ui from "@/components/ui.module.css";
import type { StudentHandIn, TaughtAssignment } from "@/lib/api";
import { plural } from "@/lib/dates";
import { useRegister } from "@/lib/use-register";
import Grader from "./grader";
import { RegisterForm } from "./register";

type Edit = Pick<StudentHandIn, "handed_in" | "marks" | "feedback">;

const toEdit = ({ handed_in, marks, feedback }: StudentHandIn): Edit => ({ handed_in, marks, feedback });
const ON_PAPER: Edit = { handed_in: true, marks: null, feedback: "" };

function State({ student, max }: { student: StudentHandIn; max: number | null }) {
  if (student.handed_in === null) return <span className={ui.badge}>Nothing yet</span>;
  if (!student.handed_in) return <span className={`${ui.badge} ${ui.bad}`}>Not handed in</span>;
  const graded = student.marks !== null || student.feedback !== "";
  return (
    <span>
      {student.marks !== null && <strong>{student.marks} / {max}</strong>}{" "}
      <span className={`${ui.badge} ${graded ? "" : ui.good}`}>
        {!graded ? "View and grade" : student.published ? "Graded" : "Graded, not shown yet"}
      </span>
    </span>
  );
}

type Props = {
  assignment: TaughtAssignment;
  href: string; // the page of the assignment
  studentId: number; // whose work is open in the window
  onSaved: () => void;
};

/** The work of every student. Clicking one opens it in a window over the page. */
export default function HandIns({ assignment, href, studentId, onSaved }: Props) {
  const router = useRouter();
  const register = useRegister<StudentHandIn, Edit>(
    `/teaching/assignments/${assignment.id}`, "hand-ins", toEdit, (edit) => edit, onSaved,
  );
  const { students, busy } = register;
  const place = students.findIndex((s) => s.id === studentId);
  const next = place < 0 ? undefined : students[place + 1];
  const open = students.filter((s) => s.handed_in === null);
  const recorded = students.length - open.length;

  return (
    <>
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
            onYes={() => register.saveAll(open, ON_PAPER)}
          />
        )}
      </RegisterForm>
      {place >= 0 && (
        <Grader
          key={studentId}
          assignment={assignment}
          student={students[place]}
          hasNext={next !== undefined}
          onSaved={(saved) => {
            register.replace(saved);
            onSaved();
          }}
          onNext={() => router.replace(`${href}&student=${next!.id}`, { scroll: false })}
          onClose={() => router.replace(href, { scroll: false })}
        />
      )}
    </>
  );
}
