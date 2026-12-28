"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { SavedNote } from "@/components/notes";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { LibraryFile, NoteSummary, Subject } from "@/lib/api";
import { fromUtc } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";
import NewNotes from "./new-notes";
import styles from "./notes-page.module.css";

function Overview({ topic, subjectId }: { topic: string; subjectId: number | null }) {
  const subjects = useLoad<Subject[]>("/subjects");
  const files = useLoad<LibraryFile[]>("/files");
  const notes = useLoad<NoteSummary[]>("/notes");
  const error = subjects.error || files.error || notes.error;

  function reload() {
    subjects.reload();
    files.reload();
    notes.reload();
  }

  return (
    <>
      <h1 className={ui.title}>Study notes</h1>
      <p className={ui.lead}>
        Turn the material in your <Link href="/library">library</Link> into clear notes, then
        highlight what matters.
      </p>
      {subjects.data && files.data && notes.data ? (
        <>
          <NewNotes
            key={`${subjectId}/${topic}`}
            subjects={subjects.data}
            files={files.data}
            topic={topic}
            subjectId={subjectId}
          />
          <section className={ui.card} aria-label="Saved notes">
            <h2>Saved notes</h2>
            {notes.data.length === 0 && <p className={ui.small}>None yet.</p>}
            <ul className={styles.list}>
              {notes.data.map((note) => (
                <li key={note.id}>
                  <Link href={`/notes?id=${note.id}`}>{note.title}</Link>
                  <span className={ui.small}>{fromUtc(note.created_at)}</span>
                </li>
              ))}
            </ul>
          </section>
        </>
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading your notes…</p>
      )}
    </>
  );
}

export default function Notes() {
  const router = useRouter();
  const query = useSearchParams();
  const id = Number(query.get("id"));
  if (!id) {
    return (
      <Overview topic={query.get("topic") ?? ""} subjectId={Number(query.get("subject")) || null} />
    );
  }
  return (
    <>
      <h1 className={ui.title}>Study notes</h1>
      <p className={ui.lead}>
        <Link href="/notes">All notes</Link>
      </p>
      <SavedNote key={id} id={id} onDeleted={() => router.replace("/notes")} />
    </>
  );
}
