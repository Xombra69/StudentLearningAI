import type { Metadata } from "next";
import { Suspense } from "react";
import ClassQuiz from "./class-quiz";

export const metadata: Metadata = { title: "Class quiz | Study Assistant" };

export default function ClassQuizPage() {
  return (
    <Suspense>
      <ClassQuiz />
    </Suspense>
  );
}
