"use client";

import Link from "next/link";
import Back from "@/components/back";
import ui from "@/components/ui.module.css";
import type { LibraryFile, NoteSummary, Subject } from "@/lib/api";
import { dateOf, plural } from "@/lib/dates";
import styles from "./notes-page.module.css";
import SubjectFiles from "./subject-files";
import { colourOf } from "./subject-tiles";
import StudyMaterial from "./study-material";

type Props = {
  subject: Subject;
  subjects: Subject[];
  files: LibraryFile[];
  notes: NoteSummary[];
  topic: string;
};

/** One subject: its material, and the notes made from it. */
export default function SubjectPage({ subject, subjects, files: all, notes, topic }: Props) {
  const files = all.filter((file) => file.subject_id === subject.id);
  const mine = notes.filter((note) => note.subject_id === subject.id);

  return (
    <>
      <Back href="/notes">All subjects</Back>
      <header className={`${styles.banner} ${colourOf(subject, subjects)}`}>
        <h1 className={ui.title}>{subject.name}</h1>
        <p>
          {plural(files.length, "file")} · {plural(mine.length, "note")}
          {subject.exam_date && ` · Exam on ${dateOf(subject.exam_date)}`}
        </p>
        <Link href={`/notes?subject=${subject.id}&settings=1`} className={styles.settings}>
          Settings
        </Link>
      </header>

      <section className={ui.card} aria-label="Material">
        <h2>Material</h2>
        {files.length > 0 ? (
          <SubjectFiles subject={subject} files={files} />
        ) : (
          <p>
            Nothing here yet. <Link href={`/notes?add=${subject.id}`}>Add notes to this subject</Link>
          </p>
        )}
      </section>

      {(files.length > 0 || mine.length > 0) && (
        <StudyMaterial subjectId={subject.id} files={files} notes={mine} topic={topic} />
      )}
    </>
  );
}
