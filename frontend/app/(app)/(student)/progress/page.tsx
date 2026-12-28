import type { Metadata } from "next";
import { Suspense } from "react";
import Progress from "./progress";

export const metadata: Metadata = { title: "Progress | Study Assistant" };

export default function ProgressPage() {
  return (
    <Suspense>
      <Progress />
    </Suspense>
  );
}
