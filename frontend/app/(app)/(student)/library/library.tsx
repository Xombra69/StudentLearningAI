"use client";

import Link from "next/link";
import { useEffect } from "react";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { FilesAdded, LibraryFile, Subject } from "@/lib/api";
import { useJob } from "@/lib/use-job";
import { useLoad } from "@/lib/use-load";
import AddFiles from "./add-files";
import SubjectFiles from "./subject-files";

const MB = 1024 * 1024;
const MOST = 100; // MB for each student

export default function Library() {
  const subjects = useLoad<Subject[]>("/subjects");
  const files = useLoad<LibraryFile[]>("/files");
  const adding = useJob<FilesAdded>("files");
  const { forget, result } = adding;
  const { reload: reloadFiles } = files;

  // New files have been read: show them in the list
  useEffect(() => {
    if (!result) return;
    forget();
    reloadFiles();
  }, [forget, reloadFiles, result]);

  function changed() {
    adding.clear(); // "Added notes.pdf" is out of date once something is moved or removed
    reloadFiles();
    subjects.reload();
  }

  const error = subjects.error || files.error;
  let content;
  if (!subjects.data || !files.data) {
    content = error ? (
      <Problem
        text={error}
        onRetry={() => {
          subjects.reload();
          files.reload();
        }}
      />
    ) : (
      <p role="status">Loading your library…</p>
    );
  } else if (subjects.data.length === 0) {
    content = (
      <p className={ui.card}>
        Files are kept in subjects, and you have none yet.{" "}
        <Link href="/subjects">Add your first subject</Link>, then come back.
      </p>
    );
  } else {
    const used = files.data.reduce((sum, file) => sum + file.size, 0) / MB;
    const all = subjects.data;
    content = (
      <>
        <AddFiles subjects={all} job={adding} />
        <p className={`${ui.small} ${ui.more}`}>
          Your files use {used.toFixed(1)} of {MOST} MB.
        </p>
        {all.map((subject) => (
          <SubjectFiles
            key={subject.id}
            subject={subject}
            files={files.data!.filter((file) => file.subject_id === subject.id)}
            others={all.filter((other) => other.id !== subject.id)}
            onChange={changed}
          />
        ))}
      </>
    );
  }

  return (
    <>
      <h1 className={ui.title}>My library</h1>
      <p className={ui.lead}>
        Your own study material, sorted by <Link href="/subjects">subject</Link>. Notes, answers,
        quizzes and study plans are made from these files.
      </p>
      {content}
    </>
  );
}
