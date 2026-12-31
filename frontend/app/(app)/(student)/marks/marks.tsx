"use client";

import Link from "next/link";
import admin from "@/components/admin.module.css";
import { Row, Rows } from "@/components/row";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { MyCourse } from "@/lib/api";
import { dateOf, dayAndTime } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";
import { AssignmentState } from "../my-assignments/my-assignments";

function ExamResult({ exam }: { exam: MyCourse["exams"][number] }) {
  if (!exam.published) return <span className={ui.badge}>Not published yet</span>;
  if (exam.absent) return <span className={`${ui.badge} ${ui.bad}`}>Absent</span>;
  return <strong>{exam.marks} / {exam.max_marks}</strong>;
}

type ClassQuiz = NonNullable<MyCourse["quizzes"]>[number];

function QuizResult({ quiz }: { quiz: ClassQuiz }) {
  if (quiz.score !== null) return <strong>{quiz.score} / {quiz.total}</strong>;
  if (quiz.handed_in_at) return <span className={ui.badge}>Handed in</span>;
  if (quiz.state === "open") return <span className={`${ui.badge} ${ui.good}`}>Open now</span>;
  if (quiz.state === "scheduled") return <span className={ui.badge}>Not open yet</span>;
  return <span className={`${ui.badge} ${ui.bad}`}>Not handed in</span>;
}

export default function Marks() {
  const { data, error, reload } = useLoad<MyCourse[]>("/my-courses");

  return (
    <>
      <h1 className={ui.title}>Marks</h1>
      <p className={ui.lead}>
        Your official exam marks, assignments and class quizzes. Something wrong? Ask the faculty of that subject.
      </p>
      {data === null ? (
        error ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">Loading your marks…</p>
        )
      ) : data.length === 0 ? (
        <p className={ui.card}>
          You have no subjects yet. <Link href="/registration">Register for a course</Link> to get them.
        </p>
      ) : (
        data.map((course) => (
          <section key={course.id} className={ui.card} aria-label={`${course.code} ${course.name}`}>
            <h2>
              {course.code} · {course.name}
            </h2>
            {course.term && <p className={ui.small}>{course.term}</p>}
            <h3 className={admin.part}>Exams</h3>
            {course.exams.length === 0 && <p className={ui.small}>No exams yet.</p>}
            <ul className={admin.list}>
              {course.exams.map((exam) => (
                <li key={exam.id} className={admin.line}>
                  <span className={admin.who}>
                    {exam.name}
                    <small>
                      {exam.type} · out of {exam.max_marks}
                      {exam.exam_date && ` · ${dateOf(exam.exam_date)}`}
                    </small>
                  </span>
                  <ExamResult exam={exam} />
                </li>
              ))}
            </ul>
            <h3 className={admin.part}>Assignments</h3>
            {course.assignments.length === 0 && <p className={ui.small}>No assignments yet.</p>}
            <Rows>
              {course.assignments.map((assignment) => (
                <Row
                  key={assignment.id}
                  href={`/my-assignments?id=${assignment.id}`}
                  name={assignment.title}
                  about={`Hand in by ${dayAndTime(assignment.due_at)}`}
                >
                  <AssignmentState assignment={assignment} />
                </Row>
              ))}
            </Rows>
            <h3 className={admin.part}>Class quizzes</h3>
            {!course.quizzes?.length && <p className={ui.small}>No class quizzes yet.</p>}
            <Rows>
              {course.quizzes?.map((quiz) => (
                <Row
                  key={quiz.id}
                  href={`/class-quiz?id=${quiz.id}`}
                  name={quiz.topic}
                  about={quiz.state === "open" && quiz.closes_at && `Closes ${dayAndTime(quiz.closes_at)}`}
                >
                  <QuizResult quiz={quiz} />
                </Row>
              ))}
            </Rows>
          </section>
        ))
      )}
      <section className={ui.card} aria-label="Who can see this">
        <h2>What your faculty can see</h2>
        <p>
          The faculty of a subject can see your exam marks, attendance, class quiz scores and assignments
          in that subject, with the files you hand in. They use them to notice who may need help.
          Administrators can see these records too, but not the files you hand in. Neither can see your
          chat, your notes or the files you add to Notes.
        </p>
        <p>
          They see practice results only if you share a subject with
          them. You choose this in the settings of each subject on the <Link href="/notes">Notes</Link> page.
        </p>
      </section>
    </>
  );
}
