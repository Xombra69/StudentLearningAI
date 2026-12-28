import type { Metadata } from "next";
import { Suspense } from "react";
import Quizzes from "./quizzes";

export const metadata: Metadata = { title: "Quiz | Study Assistant" };

export default function QuizPage() {
  return (
    <Suspense>
      <Quizzes />
    </Suspense>
  );
}
