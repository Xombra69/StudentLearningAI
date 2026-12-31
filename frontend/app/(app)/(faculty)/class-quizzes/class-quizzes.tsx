"use client";

import Courses from "../teaching/courses";
import Quizzes from "../teaching/quizzes";

export default function ClassQuizzes() {
  return (
    <Courses
      title="Class quizzes"
      lead="Write a quiz yourself, or let AI draft one from your material. Check it, then publish it for your students."
    >
      {(course, { reload }) => <Quizzes course={course} onChange={reload} />}
    </Courses>
  );
}
