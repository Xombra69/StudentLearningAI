import type { Metadata } from "next";
import AssignmentsOfCourses from "./assignments";

export const metadata: Metadata = { title: "Assignments | Study Assistant" };

export default function AssignmentsOfCoursesPage() {
  return <AssignmentsOfCourses />;
}
