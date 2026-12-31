"use client";

import admin from "@/components/admin.module.css";
import Courses from "../teaching/courses";

export default function Support() {
  return (
    <Courses
      title="Student support"
      lead="A student is listed if their average in a subject is below 40%, they were absent from two or more exams, or they did not hand in two or more assignments. Only what you recorded counts, published or not. These are fixed rules, not AI. Students do not see this list, and it changes nothing for them: use it to offer help."
    >
      {(course) =>
        course.support.length === 0 ? (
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
        )
      }
    </Courses>
  );
}
