"use client";

import { useState } from "react";
import { ActionRow } from "@/components/row";
import type { TaughtCourse } from "@/lib/api";
import { saveFile } from "@/lib/download";
import { explain, useSession } from "@/lib/session";

/** The box that downloads the marks and attendance of a subject as an Excel file. */
export default function MarksDownload({ course }: { course: TaughtCourse }) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function download() {
    setBusy(true);
    setError("");
    try {
      const data = await request<Blob>(`/teaching/courses/${course.id}/marks-file`);
      const name = [course.code, course.term, "marks and attendance"].filter(Boolean).join(" ");
      saveFile(data, `${name.replace(/[\\/:*?"<>|]/g, "-")}.xlsx`);
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  return (
    <ActionRow
      name="Download marks and attendance"
      about={busy ? "Preparing the file…" : "An Excel file, also with results you have not published"}
      problem={error}
      disabled={busy}
      onClick={download}
    />
  );
}
