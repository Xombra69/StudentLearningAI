"use client";

import { useSearchParams } from "next/navigation";
import Courses from "../teaching/courses";
import QuizPanel from "../teaching/quiz-panel";
import Quizzes from "../teaching/quizzes";

export default function ClassQuizzes() {
  const id = useSearchParams().get("id");
  if (id) return <QuizPanel key={id} id={id} />;
  return (
    <Courses
      title="Class quizzes"
      lead="Click a quiz to open it. Write a new one yourself, or let AI draft one from your material. Check it, then publish it for your students."
    >
      {(course) => <Quizzes course={course} />}
    </Courses>
  );
}
