import type { Metadata } from "next";
import Courses from "./courses";

export const metadata: Metadata = { title: "Courses | Study Assistant" };

export default function CoursesPage() {
  return <Courses />;
}
