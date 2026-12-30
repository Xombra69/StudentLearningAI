import type { Metadata } from "next";
import ClassQuizzes from "./class-quizzes";

export const metadata: Metadata = { title: "Class quizzes | Study Assistant" };

export default function ClassQuizzesPage() {
  return <ClassQuizzes />;
}
