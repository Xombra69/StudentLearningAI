import type { Metadata } from "next";
import { Suspense } from "react";
import MyAssignments from "./my-assignments";

export const metadata: Metadata = { title: "Assignments | Study Assistant" };

export default function MyAssignmentsPage() {
  return (
    <Suspense>
      <MyAssignments />
    </Suspense>
  );
}
