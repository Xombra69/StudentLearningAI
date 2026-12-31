"use client";

import Link from "next/link";
import { useState, type SyntheticEvent } from "react";
import ui from "@/components/ui.module.css";
import type { LibraryFile, NoteSummary, Subject, SubjectDetail } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import styles from "./notes-page.module.css";

const COLOURS = 8; // see .colour0 to .colour7

/** Subjects keep their colour, and the first eight never share one. */
export function colourOf(subject: Subject, all: Subject[]) {
  const place = all.filter((other) => other.id < subject.id).length;
  return styles[`colour${place % COLOURS}`];
}

function examText({ state, days }: Subject["exam"]) {
  if (state === "today") return "Exam today";
  return state === "ahead" ? `Exam in ${plural(days ?? 0, "day")}` : "";
}

function AddSubject({ onAdded }: { onAdded: (subject: Subject) => void }) {
  const { request } = useSession();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function add(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name")).trim();
    if (!name) return;
    setBusy(true);
    setError("");
    try {
      onAdded(await request<SubjectDetail>("/subjects", "POST", { name }));
      setOpen(false);
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  if (!open) {
    return (
      <button type="button" className={`${styles.tile} ${styles.add}`} onClick={() => setOpen(true)}>
        <span aria-hidden="true" className={styles.plus}>
          +
        </span>
        Add subject
      </button>
    );
  }
  return (
    <form onSubmit={add} className={`${styles.tile} ${styles.adding}`}>
      <label className={ui.field}>
        Name
        <input name="name" required maxLength={100} autoComplete="off" autoFocus />
      </label>
      {error && (
        <p role="alert" className={ui.problem}>
          {error}
        </p>
      )}
      <div className={styles.addButtons}>
        <button type="submit" disabled={busy} className={ui.primary}>
          {busy ? "Adding…" : "Add"}
        </button>
        <button type="button" className={ui.link} onClick={() => setOpen(false)}>
          Cancel
        </button>
      </div>
    </form>
  );
}

type Props = {
  subjects: Subject[];
  files: LibraryFile[];
  notes: NoteSummary[];
  onAdded: (subject: Subject) => void;
};

export default function SubjectTiles({ subjects, files, notes, onAdded }: Props) {
  return (
    <ul className={styles.tiles} aria-label="Subjects">
      {subjects.map((subject) => {
        const fileCount = files.filter((file) => file.subject_id === subject.id).length;
        const noteCount = notes.filter((note) => note.subject_id === subject.id).length;
        const exam = examText(subject.exam);
        return (
          <li key={subject.id}>
            <Link
              href={`/notes?subject=${subject.id}`}
              className={`${styles.tile} ${styles.subject} ${colourOf(subject, subjects)}`}
            >
              <strong>{subject.name}</strong>
              <span>
                {plural(fileCount, "file")} · {plural(noteCount, "note")}
                {exam && <span className={styles.exam}>{exam}</span>}
              </span>
            </Link>
          </li>
        );
      })}
      <li>
        <AddSubject onAdded={onAdded} />
      </li>
    </ul>
  );
}
