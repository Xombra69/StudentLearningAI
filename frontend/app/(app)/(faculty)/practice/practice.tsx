"use client";

import admin from "@/components/admin.module.css";
import Section from "@/components/section";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { SharedStudy } from "@/lib/api";
import { plural } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";
import Courses from "../teaching/courses";

const LEVEL_COLOR = { Weak: ui.bad, Developing: "", Strong: ui.good };

const quizzes = (count: number) => `${count} ${count === 1 ? "quiz" : "quizzes"}`;

function week(student: SharedStudy) {
  const parts = [
    student.minutes > 0 && `${plural(student.minutes, "minute")} on ${plural(student.days, "day")}`,
    student.quizzes > 0 && quizzes(student.quizzes),
    student.missed > 0 && `${plural(student.missed, "planned session")} missed`,
  ].filter(Boolean);
  return parts.length ? parts.join(" · ") : "No study recorded";
}

function Students({ courseId, enrolled }: { courseId: number; enrolled: number }) {
  const { data, error, reload } = useLoad<SharedStudy[]>(`/teaching/courses/${courseId}/practice`);
  if (!data) {
    return error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading the results…</p>;
  }
  if (data.length === 0) return <p>No student shares a subject with this course yet.</p>;
  return (
    <>
      <p>
        {data.length} of {plural(enrolled, "student")} {data.length === 1 ? "shares" : "share"} their practice.
      </p>
      <ul className={admin.list} aria-label="Students who share their practice">
        {data.map((student) => (
          <li key={student.id}>
            <div className={admin.who}>
              {student.name}
              {student.roll_number && <small>{student.roll_number}</small>}
              <small>Last 7 days: {week(student)}</small>
            </div>
            {student.topics.length === 0 ? (
              <p className={ui.small}>No practice quizzes yet.</p>
            ) : (
              <Section title={`Topics of ${student.name} (${student.topics.length})`}>
                <ul className={admin.list}>
                  {student.topics.map((topic) => (
                    <li key={topic.topic} className={admin.line}>
                      <span className={admin.who}>
                        {topic.topic}
                        <small>{quizzes(topic.quizzes)}</small>
                      </span>
                      <span className={`${ui.badge} ${LEVEL_COLOR[topic.level]}`}>
                        {topic.level} · {topic.percent}%
                      </span>
                    </li>
                  ))}
                </ul>
              </Section>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

export default function Practice() {
  return (
    <Courses
      title="Shared practice"
      lead="Results of practice quizzes, only from students who chose to share a subject with your course. Practice is for learning: it is not a mark, and it does not count for the support list. A student who is not here has not done anything wrong."
    >
      {(course) => <Students courseId={course.id} enrolled={course.students} />}
    </Courses>
  );
}
