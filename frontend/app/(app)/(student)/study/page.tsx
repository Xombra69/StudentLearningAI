import type { Metadata } from "next";
import { Suspense } from "react";
import Study from "./study";

export const metadata: Metadata = { title: "Study | Study Assistant" };

export default function StudyPage() {
  return (
    <Suspense>
      <Study />
    </Suspense>
  );
}
