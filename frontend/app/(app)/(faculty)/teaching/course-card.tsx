"use client";

import admin from "@/components/admin.module.css";
import Section from "@/components/section";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { CourseName, TaughtCourse } from "@/lib/api";
import { dateOf, plural } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";
import Assignments from "./assignments";
import MarksForm from "./marks-form";
import Quizzes from "./quizzes";
import { Recorded } from "./register";

function Inside({ courseId }: { courseId: number }) {
  const { data: course, error, reload, update } = useLoad<TaughtCourse>(`/teaching/courses/${courseId}`);
  if (!course) {
    return error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading the course…</p>;
  }
  return (
    <>
      <p className={ui.small}>
        {[course.term, plural(course.students, "student")].filter(Boolean).join(" · ")}
      </p>

      <Section title={`Exams (${course.exams.length})`}>
        {course.exams.length === 0 && (
          <p className={ui.small}>No exams yet. An administrator sets them up.</p>
        )}
        <ul className={admin.list}>
          {course.exams.map((exam) => (
            <li key={exam.id}>
              <div className={admin.line}>
                <span className={admin.who}>
                  {exam.name}
                  <small>
                    {exam.type} · out of {exam.max_marks}
                    {exam.exam_date && ` · ${dateOf(exam.exam_date)}`}
                  </small>
                </span>
                <Recorded item={exam} students={course.students} />
              </div>
              <Section title={`Marks of ${exam.name}`}>
                <MarksForm exam={exam} onSaved={reload} />
              </Section>
            </li>
          ))}
        </ul>
      </Section>

      <Section title={`Assignments (${course.assignments.length})`}>
        <Assignments course={course} onChange={(changed) => update(() => changed)} onSaved={reload} />
      </Section>

      <Section keep title={`Class quizzes (${course.quizzes?.length ?? 0})`}>
        <Quizzes course={course} onChange={reload} />
      </Section>

      <Section title={`Students who may need support (${course.support.length})`}>
        <p className={ui.small}>
          A student is listed if their average in this course is below 40%, they were absent from two
          or more exams, or they did not hand in two or more assignments. Only what you recorded
          counts, published or not. These are fixed rules, not AI. Students do not see this list, and
          it changes nothing for them: use it to offer help.
        </p>
        {course.support.length === 0 ? (
          <p>Nobody is listed now.</p>
        ) : (
          <ul className={admin.list} aria-label="Students who may need support">
            {course.support.map((student) => (
              <li key={student.id} className={admin.who}>
                {student.name}
                {student.roll_number && <small>{student.roll_number}</small>}
                <small>{student.reasons.join(" · ")}</small>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </>
  );
}

export default function CourseCard({ course }: { course: CourseName }) {
  return (
    <section className={ui.card} aria-label={`${course.code} ${course.name}`}>
      <h2>
        {course.code} · {course.name}
      </h2>
      <Inside courseId={course.id} />
    </section>
  );
}
