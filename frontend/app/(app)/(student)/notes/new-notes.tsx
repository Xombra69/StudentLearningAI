"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type SyntheticEvent } from "react";
import { DraftNote, writingText } from "@/components/notes";
import ui from "@/components/ui.module.css";
import type { LibraryFile, NotesDraft, Subject } from "@/lib/api";
import { useJob } from "@/lib/use-job";
import styles from "./notes-page.module.css";

type Props = {
  subjects: Subject[];
  files: LibraryFile[];
  topic: string;
  subjectId: number | null;
};

export default function NewNotes({ subjects, files, topic, subjectId: wanted }: Props) {
  const router = useRouter();
  const job = useJob<NotesDraft>("notes");
  // 0 means all subjects, also for a subject without files
  const [subjectId, setSubjectId] = useState(() =>
    wanted && files.some((file) => file.subject_id === wanted) ? wanted : 0,
  );
  const [ticked, setTicked] = useState<string[]>([]);

  if (files.length === 0) {
    return (
      <p className={ui.card}>
        Add study material to your <Link href="/library">library</Link> first.
      </p>
    );
  }

  const shown = files.filter((file) => !subjectId || file.subject_id === subjectId);
  // The same name can be in two subjects
  const names = [...new Set(shown.map((file) => file.name))].sort((a, b) => a.localeCompare(b));
  const chosen = ticked.filter((name) => names.includes(name));

  function write(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const focus = String(new FormData(event.currentTarget).get("topic")).trim();
    job.start("/notes/generate", { files: chosen, topic: focus, subject_id: subjectId || null });
  }

  return (
    <>
      <section className={ui.card} aria-label="Write notes">
        <h2>Write notes</h2>
        <form onSubmit={write} className={styles.form}>
          <label className={ui.field}>
            Subject
            <select value={subjectId} onChange={(event) => setSubjectId(Number(event.target.value))}>
              <option value={0}>All subjects</option>
              {subjects
                .filter((subject) => files.some((file) => file.subject_id === subject.id))
                .map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.name}
                  </option>
                ))}
            </select>
          </label>
          <fieldset className={styles.files}>
            <legend>Files to use. Tick none to use them all.</legend>
            {names.map((name) => (
              <label key={name}>
                <input
                  type="checkbox"
                  checked={chosen.includes(name)}
                  onChange={() =>
                    setTicked(
                      chosen.includes(name)
                        ? ticked.filter((other) => other !== name)
                        : [...ticked, name],
                    )
                  }
                />
                <span>{name}</span>
              </label>
            ))}
          </fieldset>
          <label className={ui.field}>
            Focus on one topic (optional)
            <input name="topic" maxLength={200} autoComplete="off" defaultValue={topic} />
          </label>
          <div className={ui.row}>
            <button type="submit" disabled={job.working} className={ui.primary}>
              {job.working ? "Writing…" : "Write notes"}
            </button>
          </div>
          {job.result && (
            <p className={ui.small}>Writing new notes replaces the unsaved ones below.</p>
          )}
          <p role="status" className={ui.small}>
            {job.working && writingText(job)}
          </p>
          <p role="alert" className={ui.problem}>
            {job.error}
          </p>
        </form>
      </section>
      {job.result && (
        <DraftNote
          draft={job.result}
          onSaved={(note) => {
            job.clear();
            router.push(`/notes?id=${note.id}`);
          }}
          onDiscard={job.clear}
        />
      )}
    </>
  );
}
