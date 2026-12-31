import type { Metadata } from "next";
import { Suspense } from "react";
import Courses from "./courses";

export const metadata: Metadata = { title: "Courses | Study Assistant" };

export default function CoursesPage() {
  return (
    <Suspense>
      <Courses />
    </Suspense>
  );
}
