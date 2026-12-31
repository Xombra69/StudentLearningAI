"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import Section from "@/components/section";
import ui from "@/components/ui.module.css";
import type { FilesAdded, LibraryFile, NoteSummary, Subject } from "@/lib/api";
import { dateOf, plural } from "@/lib/dates";
import { useJob } from "@/lib/use-job";
import AddFiles from "./add-files";
import NotesList from "./notes-list";
import styles from "./notes-page.module.css";
import ShareForm from "./share-form";
import SubjectFiles from "./subject-files";
import SubjectSettings from "./subject-settings";
import { colourOf } from "./subject-tiles";
import StudyMaterial from "./study-material";

type Props = {
  subject: Subject;
  subjects: Subject[];
  files: LibraryFile[];
  notes: NoteSummary[];
  topic: string;
  onSubject: (subject: Subject) => void;
  onReload: () => void;
};

/** Everything of one subject: its material, its notes, and studying it. */
export default function SubjectPage({ subject, subjects, files: all, notes, topic, onSubject, onReload }: Props) {
  const router = useRouter();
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

  function changed() {
    adding.clear(); // "Added notes.pdf" is out of date once something is moved or removed
    onReload();
  }

  return (
    <>
      <p className={styles.back}>
        <Link href="/notes">← All subjects</Link>
      </p>
      <header className={`${styles.banner} ${colourOf(subject, subjects)}`}>
        <h1 className={ui.title}>{subject.name}</h1>
        <p>
          {plural(files.length, "file")} · {plural(mine.length, "note")}
          {subject.exam_date && ` · Exam on ${dateOf(subject.exam_date)}`}
        </p>
      </header>

      <section className={ui.card} aria-label="Material">
        <h2>Material</h2>
        {files.length > 0 ? (
          <SubjectFiles
            subject={subject}
            files={files}
            others={subjects.filter((other) => other.id !== subject.id)}
            onChange={changed}
          />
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

      <section className={ui.card} aria-label="Subject settings">
        <h2>Settings</h2>
        <Section title="Name, exam date or delete">
          <SubjectSettings
            key={`${subject.name}/${subject.exam_date}`}
            subject={subject}
            files={files.length}
            onChange={onSubject}
            onDeleted={() => {
              onReload();
              router.replace("/notes");
            }}
          />
        </Section>
        <Section title={subject.course ? `Shared with the faculty of ${subject.course}` : "Share practice results"}>
          <ShareForm subject={subject} onChange={onSubject} />
        </Section>
      </section>
    </>
  );
}
