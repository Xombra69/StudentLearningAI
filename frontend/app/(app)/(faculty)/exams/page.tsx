import type { Metadata } from "next";
import Exams from "./exams";

export const metadata: Metadata = { title: "Exams | Study Assistant" };

export default function ExamsPage() {
  return <Exams />;
}
