"use client";

import Link from "next/link";
import { useEffect } from "react";
import Back from "@/components/back";
import Section from "@/components/section";
import ui from "@/components/ui.module.css";
import type { FilesAdded, LibraryFile, NoteSummary, Subject } from "@/lib/api";
import { dateOf, plural } from "@/lib/dates";
import { useJob } from "@/lib/use-job";
import AddFiles from "./add-files";
import NotesList from "./notes-list";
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
  onReload: () => void;
};

/** Everything of one subject: its material, its notes, and studying it. */
export default function SubjectPage({ subject, subjects, files: all, notes, topic, onReload }: Props) {
  const adding = useJob<FilesAdded>("files", String(subject.id));
  const { forget, result } = adding;
  const files = all.filter((file) => file.subject_id === subject.id);
  const mine = notes.filter((note) => note.subject_id === subject.id);

  // New files have been read: show them in the list
  useEffect(() => {
    if (!result) return;
    forget();
    onReload();
  }, [forget, onReload, result]);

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
          <p className={ui.small}>Add your files or notes first. Everything else is made from them.</p>
        )}
        <Section keep start={files.length === 0 || adding.working} title="Add material">
          <AddFiles subjectId={subject.id} job={adding} />
        </Section>
      </section>

      {files.length > 0 && <StudyMaterial subjectId={subject.id} files={files} topic={topic} />}

      {mine.length > 0 && (
        <section className={ui.card} aria-label="Saved notes">
          <h2>Saved notes</h2>
          <NotesList notes={mine} />
        </section>
      )}
    </>
  );
}
