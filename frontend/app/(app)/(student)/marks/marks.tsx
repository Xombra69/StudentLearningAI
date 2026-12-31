"use client";

import Link from "next/link";
import { useEffect } from "react";
import admin from "@/components/admin.module.css";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { MyCourse } from "@/lib/api";
import { dateOf, dayAndTime } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";
import styles from "./marks.module.css";

function ExamResult({ exam }: { exam: MyCourse["exams"][number] }) {
  if (!exam.published) return <span className={ui.badge}>Not published yet</span>;
  if (exam.absent) return <span className={`${ui.badge} ${ui.bad}`}>Absent</span>;
  return <strong>{exam.marks} / {exam.max_marks}</strong>;
}

function AssignmentResult({ assignment }: { assignment: MyCourse["assignments"][number] }) {
  if (!assignment.published) {
    return <span className={ui.badge}>{assignment.past ? "Deadline passed" : "Open"}</span>;
  }
  if (!assignment.handed_in) return <span className={`${ui.badge} ${ui.bad}`}>Not handed in</span>;
  if (assignment.marks === null) return <span className={`${ui.badge} ${ui.good}`}>Handed in</span>;
  return <strong>{assignment.marks} / {assignment.max_marks}</strong>;
}

type ClassQuiz = NonNullable<MyCourse["quizzes"]>[number];

function QuizResult({ quiz }: { quiz: ClassQuiz }) {
  const link = (text: string) => <Link href={`/class-quiz?id=${quiz.id}`} aria-label={`${text}: ${quiz.topic}`}>{text}</Link>;
  if (quiz.score !== null) return <span><strong>{quiz.score} / {quiz.total}</strong> · {link("See answers")}</span>;
  if (quiz.handed_in_at) return <span className={ui.badge}>Handed in</span>;
  if (quiz.state === "open") return link("Take quiz");
  if (quiz.state === "scheduled") return <span className={ui.badge}>Not open yet</span>;
  return <span className={`${ui.badge} ${ui.bad}`}>Not handed in</span>;
}

export default function Marks() {
  const { data, error, reload } = useLoad<MyCourse[]>("/my-courses");

  // The Today page links to one assignment, which is only here once the courses have loaded
  const loaded = data !== null;
  useEffect(() => {
    if (loaded && location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }, [loaded]);

  return (
    <>
      <h1 className={ui.title}>Marks</h1>
      <p className={ui.lead}>
        Your official exam marks, assignments and class quizzes. Something wrong? Ask the faculty of that course.
      </p>
      {data === null ? (
        error ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">Loading your courses…</p>
        )
      ) : data.length === 0 ? (
        <p className={ui.card}>You are not in any course yet. Your college adds you.</p>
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
            <ul className={admin.list}>
              {course.assignments.map((assignment) => (
                <li key={assignment.id} id={`assignment-${assignment.id}`} className={styles.assignment}>
                  <div className={admin.line}>
                    <span className={admin.who}>
                      {assignment.title}
                      <small>
                        Hand in by {dayAndTime(assignment.due_at)}
                        {assignment.max_marks !== null && ` · out of ${assignment.max_marks}`}
                      </small>
                    </span>
                    <AssignmentResult assignment={assignment} />
                  </div>
                  {assignment.instructions && <p className={styles.text}>{assignment.instructions}</p>}
                  {assignment.feedback && (
                    <p className={styles.text}>
                      <strong>Feedback:</strong> {assignment.feedback}
                    </p>
                  )}
                </li>
              ))}
            </ul>
            <h3 className={admin.part}>Class quizzes</h3>
            {!course.quizzes?.length && <p className={ui.small}>No class quizzes yet.</p>}
            <ul className={admin.list}>
              {course.quizzes?.map((quiz) => (
                <li key={quiz.id} className={admin.line}>
                  <span className={admin.who}>
                    {quiz.topic}
                    {quiz.state === "open" && quiz.closes_at && <small>Closes {dayAndTime(quiz.closes_at)}</small>}
                  </span>
                  <QuizResult quiz={quiz} />
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
      <section className={ui.card} aria-label="Who can see this">
        <h2>What your faculty can see</h2>
        <p>
          The faculty of a course can see your exam marks, attendance, assignments and class quiz scores
          in that course, and use them to notice who may need help. Administrators can see
          these records too. Neither can see your files, notes or chat.
        </p>
        <p>
          They see practice results only if you share a subject with their
          course. You choose this in the settings of each subject on the <Link href="/notes">Notes</Link> page.
        </p>
      </section>
    </>
  );
}
