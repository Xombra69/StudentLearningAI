import type { Metadata } from "next";
import Subjects from "./subjects";

export const metadata: Metadata = { title: "Subjects | Study Assistant" };

export default function SubjectsPage() {
  return <Subjects />;
}
