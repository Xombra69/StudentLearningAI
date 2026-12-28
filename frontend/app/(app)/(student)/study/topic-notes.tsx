"use client";

import Link from "next/link";
import { DraftNote, SavedNote, writingText } from "@/components/notes";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { LibraryFile, NotesDraft, NoteSummary } from "@/lib/api";
import { useJob } from "@/lib/use-job";
import { useLoad } from "@/lib/use-load";
import styles from "./study.module.css";

const TITLE_LENGTH = 80; // the backend shortens titles to this

/** Notes on the topic of a session: the saved ones, or a button to write them. */
export default function TopicNotes({ topic, subjectId }: { topic: string; subjectId: number | null }) {
  const notes = useLoad<NoteSummary[]>("/notes");
  const files = useLoad<LibraryFile[]>("/files");
  const job = useJob<NotesDraft>("notes", topic);

  if (!notes.data || !files.data) {
    const error = notes.error || files.error;
    if (!error) return <p role="status">Loading your notes…</p>;
    return (
      <Problem
        text={error}
        onRetry={() => {
          notes.reload();
          files.reload();
        }}
      />
    );
  }

  const title = [...topic].slice(0, TITLE_LENGTH).join("").toLowerCase();
  const saved = notes.data.find((note) => note.title.toLowerCase() === title);
  if (saved) return <SavedNote key={saved.id} id={saved.id} />;

  if (job.result) {
    return (
      <DraftNote
        draft={job.result}
        onSaved={(note) => {
          job.clear();
          notes.update((old) => [note, ...old]);
        }}
        onDiscard={job.clear}
      />
    );
  }

  // A subject without files is searched as all subjects
  const scope = files.data.some((file) => file.subject_id === subjectId) ? subjectId : null;
  return (
    <section className={ui.card} aria-label="Notes">
      <h2>Notes</h2>
      {files.data.length === 0 ? (
        <p>
          Add study material to your <Link href="/library">library</Link> to get notes on this topic.
        </p>
      ) : (
        <>
          <p className={ui.small}>Written from your library and focused on this topic.</p>
          <button
            type="button"
            disabled={job.working}
            onClick={() => job.start("/notes/generate", { topic, subject_id: scope })}
            className={`${ui.primary} ${styles.done}`}
          >
            {job.working ? "Writing…" : "Write notes on this topic"}
          </button>
          <p role="status" className={ui.small}>
            {job.working && writingText(job)}
          </p>
          <p role="alert" className={ui.problem}>
            {job.error}
          </p>
        </>
      )}
    </section>
  );
}
