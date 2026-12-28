"use client";

import { useState, type SyntheticEvent } from "react";
import ui from "@/components/ui.module.css";
import type { FilesAdded, Subject } from "@/lib/api";
import type { useJob } from "@/lib/use-job";
import styles from "./library.module.css";

const MB = 1024 * 1024;
const MOST_FILES = 5;
const MOST_TOGETHER = 29 * MB; // the backend refuses requests over 30 MB
const TYPES = ".pdf,.docx,.txt,.md";

function problemWith(files: File[]) {
  if (files.length === 0) return "Choose a file first.";
  if (files.length > MOST_FILES) return `Add up to ${MOST_FILES} files at a time.`;
  const wrong = files.find((f) => !TYPES.split(",").some((t) => f.name.toLowerCase().endsWith(t)));
  if (wrong) return `${wrong.name}: use a PDF, Word (.docx), text or Markdown file.`;
  const large = files.find((f) => f.size > 10 * MB);
  if (large) return `${large.name} is larger than 10 MB.`;
  const together = files.reduce((sum, f) => sum + f.size, 0);
  return together > MOST_TOGETHER ? "Together these files are too large. Add fewer at a time." : "";
}

type Props = { subjects: Subject[]; job: ReturnType<typeof useJob<FilesAdded>> };

export default function AddFiles({ subjects, job }: Props) {
  const [chosen, setChosen] = useState<number | null>(null);
  const [pasting, setPasting] = useState(false);
  const [error, setError] = useState("");
  // The chosen subject may have been deleted meanwhile
  const subjectId = subjects.some((s) => s.id === chosen) ? chosen! : subjects[0].id;

  async function add(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    let started;
    if (pasting) {
      const title = String(data.get("title")).trim();
      const text = String(data.get("text"));
      if (!title || !text.trim()) return setError("Enter a title and some text.");
      setError("");
      started = job.start(`/subjects/${subjectId}/pasted-notes`, { title, text });
    } else {
      const files = data.getAll("files").filter((f): f is File => f instanceof File && !!f.name);
      const problem = problemWith(files);
      setError(problem);
      if (problem) return;
      const upload = new FormData();
      for (const file of files) upload.append("files", file);
      started = job.start(`/subjects/${subjectId}/files`, upload);
    }
    if (await started) form.reset(); // after a refusal, nothing has to be typed again
  }

  let progress = "";
  if (job.starting) progress = pasting ? "Saving your notes…" : "Sending your files…";
  else if (job.working && job.steps) progress = `Reading file ${job.step} of ${job.steps}…`;
  else if (job.working) progress = "Waiting to be read…";

  return (
    <section className={ui.card} aria-label="Add study material">
      <h2>Add study material</h2>
      <form onSubmit={add} className={styles.form}>
        <label className={ui.field}>
          Subject
          <select value={subjectId} onChange={(event) => setChosen(Number(event.target.value))}>
            {subjects.map((subject) => (
              <option key={subject.id} value={subject.id}>
                {subject.name}
              </option>
            ))}
          </select>
        </label>
        <fieldset className={styles.ways}>
          <legend>How do you want to add it?</legend>
          <label>
            <input type="radio" name="way" checked={!pasting} onChange={() => setPasting(false)} />{" "}
            Upload files
          </label>
          <label>
            <input type="radio" name="way" checked={pasting} onChange={() => setPasting(true)} />{" "}
            Paste notes
          </label>
        </fieldset>
        {pasting ? (
          <>
            <label className={ui.field}>
              Title
              <input name="title" required maxLength={140} autoComplete="off" />
            </label>
            <label className={ui.field}>
              Notes
              <textarea name="text" rows={8} required maxLength={200_000} />
            </label>
          </>
        ) : (
          <label className={ui.field}>
            Files
            <input name="files" type="file" multiple accept={TYPES} />
            <span className={ui.small}>
              PDF, Word (.docx), text or Markdown. Up to {MOST_FILES} files of 10 MB each. Scanned
              pages without real text can&apos;t be read.
            </span>
          </label>
        )}
        <p role="alert" className={ui.problem}>
          {error || job.error}
        </p>
        <div className={ui.row}>
          <button type="submit" disabled={job.working} className={ui.primary}>
            {job.working ? "Working…" : pasting ? "Save notes" : "Add to library"}
          </button>
        </div>
      </form>
      <div role="status" className={styles.status}>
        {progress && <p>{progress}</p>}
        {job.working && !job.starting && (
          <p className={ui.small}>
            A long file can take several minutes. You can use other pages meanwhile, but the AI
            features wait until this is finished.
          </p>
        )}
        {job.result?.files.map((file) => (
          <p key={file.name} className={file.added ? ui.success : ui.problem}>
            {file.message}
          </p>
        ))}
      </div>
    </section>
  );
}
