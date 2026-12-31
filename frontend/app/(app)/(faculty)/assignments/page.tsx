import type { Metadata } from "next";
import { Suspense } from "react";
import AssignmentsOfCourses from "./assignments";

export const metadata: Metadata = { title: "Assignments | Study Assistant" };

export default function AssignmentsOfCoursesPage() {
  return (
    <Suspense>
      <AssignmentsOfCourses />
    </Suspense>
  );
}
