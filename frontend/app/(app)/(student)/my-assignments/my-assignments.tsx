"use client";

import { useSearchParams } from "next/navigation";
import Back from "@/components/back";
import FilePages from "@/components/file-pages";
import HandInFiles from "@/components/hand-in-files";
import { Row, Rows } from "@/components/row";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { MyAssignment, MyCourse } from "@/lib/api";
import { dayAndTime } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";
import HandInForm from "./hand-in-form";
import styles from "./my-assignments.module.css";

export function AssignmentState({ assignment }: { assignment: MyAssignment }) {
  if (assignment.published) {
    if (!assignment.handed_in) return <span className={`${ui.badge} ${ui.bad}`}>Not handed in</span>;
    if (assignment.marks !== null) return <strong>{assignment.marks} / {assignment.max_marks}</strong>;
  }
  if (assignment.published || assignment.handed_in_at) {
    return <span className={`${ui.badge} ${ui.good}`}>Handed in</span>;
  }
  return <span className={ui.badge}>{assignment.past ? "Deadline passed" : "To hand in"}</span>;
}

type Posted = MyAssignment & { subject: string };

function List({ title, none, items }: { title: string; none: string; items: Posted[] }) {
  return (
    <section className={ui.card} aria-label={title}>
      <h2>{title}</h2>
      {items.length === 0 && <p className={ui.small}>{none}</p>}
      <Rows>
        {items.map((assignment) => (
          <Row
            key={assignment.id}
            href={`/my-assignments?id=${assignment.id}`}
            name={assignment.title}
            about={`${assignment.subject} · hand in by ${dayAndTime(assignment.due_at)}`}
          >
            <AssignmentState assignment={assignment} />
          </Row>
        ))}
      </Rows>
    </section>
  );
}

function OneAssignment({ assignment, onSent }: { assignment: Posted; onSent: (courses: MyCourse[]) => void }) {
  const files = assignment.files ?? [];
  const marked = files.filter((file) => file.annotations?.length);
  const others = files.filter((file) => !file.annotations?.length);
  const questions = assignment.question_files ?? [];
  const open = !assignment.past && !assignment.published;
  return (
    <>
      <h1 className={ui.title}>{assignment.title}</h1>
      <p className={ui.lead}>
        {assignment.subject} · hand in by {dayAndTime(assignment.due_at)}
        {assignment.max_marks !== null && ` · out of ${assignment.max_marks}`}
      </p>
      {(assignment.instructions || questions.length > 0) && (
        <section className={ui.card} aria-label="Questions">
          <h2>Questions</h2>
          {assignment.instructions && <p className={styles.text}>{assignment.instructions}</p>}
          {questions.length > 0 && <HandInFiles files={questions} label="Question files" from="question-files" />}
        </section>
      )}
      <section className={ui.card} aria-label="Your work">
        <h2>Your work</h2>
        <p className={styles.state}>
          <AssignmentState assignment={assignment} />
          {assignment.handed_in_at && ` on ${dayAndTime(assignment.handed_in_at)}`}
        </p>
        {assignment.feedback && (
          <p className={styles.text}>
            <strong>Remarks:</strong> {assignment.feedback}
          </p>
        )}
        {others.length > 0 && <HandInFiles files={others} label="Files you handed in" />}
        {marked.length > 0 && (
          <div className={styles.marked}>
            {marked.map((file) => (
              <FilePages key={file.id} file={file} marks={file.annotations!} />
            ))}
          </div>
        )}
        {open && <HandInForm assignmentId={assignment.id} again={files.length > 0} onSent={onSent} />}
        {!open && files.length === 0 && !assignment.published && (
          <p className={ui.small}>You can no longer hand in here. Ask your faculty if you think this is wrong.</p>
        )}
      </section>
    </>
  );
}

export default function MyAssignments() {
  const id = Number(useSearchParams().get("id"));
  const { data, error, reload, update } = useLoad<MyCourse[]>("/my-courses");
  const all = data?.flatMap((course) =>
    course.assignments.map((assignment) => ({ ...assignment, subject: course.name })),
  );
  const chosen = all?.find((assignment) => assignment.id === id);
  const waiting = (a: Posted) => !a.past && !a.published && !a.handed_in_at;

  return (
    <>
      {id > 0 && <Back href="/my-assignments">All assignments</Back>}
      {chosen ? (
        <OneAssignment key={id} assignment={chosen} onSent={(changed) => update(() => changed)} />
      ) : (
        <>
          <h1 className={ui.title}>Assignments</h1>
          {!all ? (
            error ? (
              <Problem text={error} onRetry={reload} />
            ) : (
              <p role="status">Loading your assignments…</p>
            )
          ) : id > 0 ? (
            <p role="status">This assignment is no longer here.</p>
          ) : (
            <>
              <p className={ui.lead}>Click an assignment to read it and hand in your work.</p>
              <List
                title="To hand in"
                none="Nothing to hand in now."
                items={all.filter(waiting).sort((a, b) => a.due_at.localeCompare(b.due_at))}
              />
              <List
                title="Handed in and earlier"
                none="Nothing here yet."
                items={all.filter((a) => !waiting(a)).sort((a, b) => b.due_at.localeCompare(a.due_at))}
              />
            </>
          )}
        </>
      )}
    </>
  );
}
