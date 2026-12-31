"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback } from "react";
import { SavedNote } from "@/components/notes";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { LibraryFile, NoteSummary, Subject } from "@/lib/api";
import { useLoad } from "@/lib/use-load";
import NotesList from "./notes-list";
import styles from "./notes-page.module.css";
import SubjectPage from "./subject-page";
import SubjectTiles from "./subject-tiles";

function Subjects({ topic, subjectId }: { topic: string; subjectId: number | null }) {
  const subjects = useLoad<Subject[]>("/subjects");
  const files = useLoad<LibraryFile[]>("/files");
  const notes = useLoad<NoteSummary[]>("/notes");
  const { reload: reloadSubjects, update } = subjects;
  const { reload: reloadFiles } = files;
  const { reload: reloadNotes } = notes;
  const error = subjects.error || files.error || notes.error;

  const reload = useCallback(() => {
    reloadSubjects();
    reloadFiles();
    reloadNotes();
  }, [reloadSubjects, reloadFiles, reloadNotes]);

  if (!subjects.data || !files.data || !notes.data) {
    return (
      <>
        <h1 className={ui.title}>Notes</h1>
        {error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading your subjects…</p>}
      </>
    );
  }

  const subject = subjects.data.find((s) => s.id === subjectId);
  if (subject) {
    return (
      <SubjectPage
        key={`${subject.id}/${topic}`}
        subject={subject}
        subjects={subjects.data}
        files={files.data}
        notes={notes.data}
        topic={topic}
        onSubject={(changed) => update((old) => old.map((s) => (s.id === changed.id ? changed : s)))}
        onReload={reload}
      />
    );
  }

  const others = notes.data.filter((note) => !note.subject_id);
  return (
    <>
      <h1 className={ui.title}>Notes</h1>
      <p className={ui.lead}>Open a subject to add material, get notes from it or study one topic.</p>
      <SubjectTiles
        subjects={subjects.data}
        files={files.data}
        notes={notes.data}
        onAdded={(added) => update((old) => [...old, added])}
      />
      {others.length > 0 && (
        <section className={ui.card} aria-label="Notes without a subject">
          <h2>Notes without a subject</h2>
          <NotesList notes={others} />
        </section>
      )}
    </>
  );
}

function OneNote({ id }: { id: number }) {
  const router = useRouter();
  const notes = useLoad<NoteSummary[]>("/notes");
  const subjectId = notes.data?.find((note) => note.id === id)?.subject_id;
  const back = subjectId ? `/notes?subject=${subjectId}` : "/notes";
  return (
    <>
      <p className={styles.back}>
        <Link href={back}>← {subjectId ? "Back to the subject" : "All subjects"}</Link>
      </p>
      <SavedNote id={id} onDeleted={() => router.replace(back)} />
    </>
  );
}

export default function Notes() {
  const query = useSearchParams();
  const id = Number(query.get("id"));
  if (id) return <OneNote key={id} id={id} />;
  return <Subjects topic={query.get("topic") ?? ""} subjectId={Number(query.get("subject")) || null} />;
}
