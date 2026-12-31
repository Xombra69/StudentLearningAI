import type { Metadata } from "next";
import { Suspense } from "react";
import People from "./people";

export const metadata: Metadata = { title: "People | Study Assistant" };

export default function PeoplePage() {
  return (
    <Suspense>
      <People />
    </Suspense>
  );
}
