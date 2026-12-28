import type { Metadata } from "next";
import { Suspense } from "react";
import Notes from "./notes";

export const metadata: Metadata = { title: "Notes | Study Assistant" };

export default function NotesPage() {
  return (
    <Suspense>
      <Notes />
    </Suspense>
  );
}
