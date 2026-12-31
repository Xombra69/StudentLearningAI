"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect } from "react";
import Back from "@/components/back";
import { SavedNote } from "@/components/notes";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { FilesAdded, LibraryFile, NoteSummary, Subject } from "@/lib/api";
import { useJob } from "@/lib/use-job";
import { useLoad } from "@/lib/use-load";
import AddFiles from "./add-files";
import FilePage from "./file-page";
import NotesList from "./notes-list";
import styles from "./notes-page.module.css";
import SettingsPage from "./settings-page";
import SubjectPage from "./subject-page";
import SubjectTiles from "./subject-tiles";

type Wanted = {
  topic: string;
  subjectId: number | null;
  addTo: number | null;
  file: string | null;
  settings: boolean;
};

function Subjects({ topic, subjectId, addTo, file, settings }: Wanted) {
  const subjects = useLoad<Subject[]>("/subjects");
  const files = useLoad<LibraryFile[]>("/files");
  const notes = useLoad<NoteSummary[]>("/notes");
  const adding = useJob<FilesAdded>("files");
  const { forget, result } = adding;
  const { reload: reloadSubjects, update } = subjects;
  const { reload: reloadFiles } = files;
  const { reload: reloadNotes } = notes;
  const error = subjects.error || files.error || notes.error;

  const reload = useCallback(() => {
    reloadSubjects();
    reloadFiles();
    reloadNotes();
  }, [reloadSubjects, reloadFiles, reloadNotes]);

  // New files have been read: count them in the squares
  useEffect(() => {
    if (!result) return;
    forget();
    reloadFiles();
  }, [forget, reloadFiles, result]);

  if (!subjects.data || !files.data || !notes.data) {
    return (
      <>
        <h1 className={ui.title}>Notes</h1>
        {error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading your subjects…</p>}
      </>
    );
  }

  const subject = subjects.data.find((s) => s.id === subjectId);
  const change = (changed: Subject) => update((old) => old.map((s) => (s.id === changed.id ? changed : s)));
  if (subject && file) {
    return (
      <FilePage
        key={file}
        subject={subject}
        file={files.data.find((f) => f.subject_id === subject.id && f.name === file)}
        others={subjects.data.filter((other) => other.id !== subject.id)}
        onChange={reload}
      />
    );
  }
  if (subject && settings) {
    return (
      <SettingsPage
        subject={subject}
        files={files.data.filter((f) => f.subject_id === subject.id).length}
        onSubject={change}
        onReload={reload}
      />
    );
  }
  if (subject) {
    return (
      <SubjectPage
        key={`${subject.id}/${topic}`}
        subject={subject}
        subjects={subjects.data}
        files={files.data}
        notes={notes.data}
        topic={topic}
      />
    );
  }

  const others = notes.data.filter((note) => !note.subject_id);
  return (
    <>
      <h1 className={ui.title}>Notes</h1>
      <p className={ui.lead}>Add your notes to a subject, then click the subject to make notes from them.</p>
      <div className={styles.adders}>
        {subjects.data.length > 0 ? (
          <AddFiles subjects={subjects.data} start={addTo} job={adding} />
        ) : (
          <p className={ui.card}>
            You have no subjects yet. <Link href="/registration">Register for a course</Link> to get them.
          </p>
        )}
      </div>
      <SubjectTiles subjects={subjects.data} files={files.data} notes={notes.data} />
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
      <Back href={back}>{subjectId ? "Back to the subject" : "All subjects"}</Back>
      <SavedNote id={id} onDeleted={() => router.replace(back)} />
    </>
  );
}

export default function Notes() {
  const query = useSearchParams();
  const id = Number(query.get("id"));
  if (id) return <OneNote key={id} id={id} />;
  return (
    <Subjects
      topic={query.get("topic") ?? ""}
      subjectId={Number(query.get("subject")) || null}
      addTo={Number(query.get("add")) || null}
      file={query.get("file")}
      settings={query.has("settings")}
    />
  );
}
