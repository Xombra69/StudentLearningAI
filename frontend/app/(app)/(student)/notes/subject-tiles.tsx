"use client";

import Link from "next/link";
import type { LibraryFile, NoteSummary, Subject } from "@/lib/api";
import { plural } from "@/lib/dates";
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

type Props = {
  subjects: Subject[];
  files: LibraryFile[];
  notes: NoteSummary[];
};

export default function SubjectTiles({ subjects, files, notes }: Props) {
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
    </ul>
  );
}
