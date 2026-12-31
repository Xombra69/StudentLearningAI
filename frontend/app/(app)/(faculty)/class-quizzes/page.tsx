import type { Metadata } from "next";
import { Suspense } from "react";
import ClassQuizzes from "./class-quizzes";

export const metadata: Metadata = { title: "Class quizzes | Study Assistant" };

export default function ClassQuizzesPage() {
  return (
    <Suspense>
      <ClassQuizzes />
    </Suspense>
  );
}
