import type { Metadata } from "next";
import { Suspense } from "react";
import Registration from "./registration";

export const metadata: Metadata = { title: "Course registration | Study Assistant" };

export default function RegistrationPage() {
  return (
    <Suspense>
      <Registration />
    </Suspense>
  );
}
