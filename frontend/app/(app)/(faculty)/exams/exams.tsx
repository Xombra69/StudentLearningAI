"use client";

import admin from "@/components/admin.module.css";
import Section from "@/components/section";
import ui from "@/components/ui.module.css";
import { dateOf } from "@/lib/dates";
import Courses from "../teaching/courses";
import MarksForm from "../teaching/marks-form";
import { Recorded } from "../teaching/register";

export default function Exams() {
  return (
    <Courses
      title="Exams"
      lead="Enter marks and publish them. An administrator sets up the exams of a course."
    >
      {(course, { reload }) =>
        course.exams.length === 0 ? (
          <p className={ui.small}>No exams yet. An administrator sets them up.</p>
        ) : (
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
                <Section keep title={`Marks of ${exam.name}`}>
                  <MarksForm exam={exam} onSaved={reload} />
                </Section>
              </li>
            ))}
          </ul>
        )
      }
    </Courses>
  );
}
