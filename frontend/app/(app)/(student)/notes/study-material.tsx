"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type SyntheticEvent } from "react";
import { DraftNote, writingText } from "@/components/notes";
import ui from "@/components/ui.module.css";
import type { LibraryFile, NotesDraft, NoteSummary } from "@/lib/api";
import { quizLink } from "@/lib/links";
import { useJob } from "@/lib/use-job";
import NotesList from "./notes-list";
import styles from "./notes-page.module.css";

type Props = { subjectId: number; files: LibraryFile[]; notes: NoteSummary[]; topic: string };

/** Makes notes on one topic of a subject or on all of it, and lists the saved ones. */
export default function StudyMaterial({ subjectId, files, notes, topic: wanted }: Props) {
  const router = useRouter();
  const job = useJob<NotesDraft>("notes", String(subjectId));
  const [oneTopic, setOneTopic] = useState(true);
  const [topic, setTopic] = useState(wanted);
  const [ticked, setTicked] = useState<string[]>([]);
  const names = files.map((file) => file.name).sort((a, b) => a.localeCompare(b));
  const chosen = ticked.filter((name) => names.includes(name));

  function write(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    if (oneTopic && !topic.trim()) return;
    job.start("/notes/generate", {
      files: oneTopic ? [] : chosen,
      topic: oneTopic ? topic.trim() : "",
      subject_id: subjectId,
    });
  }

  return (
    <>
      <section className={ui.card} aria-label="Notes">
        <h2>Notes</h2>
        {files.length > 0 && (
          <form onSubmit={write} className={styles.form}>
            <fieldset className={ui.chips}>
              <legend>Make notes on</legend>
              <label>
                <input type="radio" name="way" checked={oneTopic} onChange={() => setOneTopic(true)} />
                One topic
              </label>
              <label>
                <input type="radio" name="way" checked={!oneTopic} onChange={() => setOneTopic(false)} />
                All the material
              </label>
            </fieldset>
            {oneTopic ? (
              <label className={ui.field}>
                Topic
                <input
                  value={topic}
                  onChange={(event) => setTopic(event.target.value)}
                  required
                  maxLength={200}
                  autoComplete="off"
                />
              </label>
            ) : (
              names.length > 1 && (
                <fieldset className={styles.files}>
                  <legend>Tick the files to use, or none for all of them.</legend>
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
              )
            )}
            <div className={styles.actions}>
              <button type="submit" disabled={job.working} className={ui.primary}>
                {job.working ? "Writing…" : "Generate notes"}
              </button>
              {oneTopic && topic.trim() && (
                <Link href={quizLink(topic.trim(), subjectId)}>Take a quiz on this topic</Link>
              )}
            </div>
            {job.result && <p className={ui.small}>Writing new notes replaces the unsaved ones below.</p>}
            <p role="status" className={ui.small}>
              {job.working && writingText(job)}
            </p>
            <p role="alert" className={ui.problem}>
              {job.error}
            </p>
          </form>
        )}
        {notes.length > 0 && (
          <>
            <h3 className={styles.saved}>Saved notes</h3>
            <NotesList notes={notes} />
          </>
        )}
      </section>
      {job.result && (
        <DraftNote
          draft={job.result}
          subjectId={subjectId}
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
