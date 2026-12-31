"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type SyntheticEvent } from "react";
import { DraftNote, writingText } from "@/components/notes";
import ui from "@/components/ui.module.css";
import type { LibraryFile, NotesDraft } from "@/lib/api";
import { quizLink } from "@/lib/links";
import { useJob } from "@/lib/use-job";
import styles from "./notes-page.module.css";

type Props = { subjectId: number; files: LibraryFile[]; topic: string };

/** Notes on everything in a subject, or on one topic of it. */
export default function StudyMaterial({ subjectId, files, topic: wanted }: Props) {
  const router = useRouter();
  const job = useJob<NotesDraft>("notes", String(subjectId));
  const [oneTopic, setOneTopic] = useState(Boolean(wanted));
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
      <section className={ui.card} aria-label="Study">
        <h2>Study</h2>
        <form onSubmit={write} className={styles.form}>
          <fieldset className={ui.chips}>
            <legend>What do you want to do?</legend>
            <label>
              <input type="radio" name="way" checked={!oneTopic} onChange={() => setOneTopic(false)} />
              Generate notes
            </label>
            <label>
              <input type="radio" name="way" checked={oneTopic} onChange={() => setOneTopic(true)} />
              Study a topic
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
              {job.working ? "Writing…" : "Write notes"}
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
