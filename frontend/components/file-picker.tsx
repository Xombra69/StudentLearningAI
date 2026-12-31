"use client";

import { useState } from "react";
import { smaller } from "@/lib/photos";
import styles from "./hand-in-files.module.css";
import ui from "./ui.module.css";

const MB = 1024 * 1024;
export const MOST_FILES = 10;
const MOST_TOGETHER = 25 * MB;

type Props = { label: string; note?: string; files: File[]; disabled: boolean; onChange: (files: File[]) => void };

/** Chooses photos, PDF or Word files. They can be added one after the other, such as page by page. */
export default function FilePicker({ label, note = "", files, disabled, onChange }: Props) {
  const [reading, setReading] = useState(false);
  const [problem, setProblem] = useState("");

  async function add(chosen: File[]) {
    setReading(true);
    setProblem("");
    const ready = [...files];
    for (const file of chosen) {
      const isPhoto = file.type.startsWith("image/");
      const usable = isPhoto ? await smaller(file) : /\.(pdf|docx)$/i.test(file.name) ? file : null;
      if (!usable) {
        setProblem(
          isPhoto
            ? `${file.name} could not be read. Save it as a JPG first.`
            : `${file.name}: use a photo, a PDF or a Word (.docx) file.`,
        );
      } else if (usable.size > 10 * MB) setProblem(`${file.name} is larger than 10 MB.`);
      else if (ready.length === MOST_FILES) setProblem(`Choose up to ${MOST_FILES} files.`);
      else if (ready.reduce((sum, f) => sum + f.size, usable.size) > MOST_TOGETHER)
        setProblem("Together these files are too large. The limit is 25 MB.");
      else ready.push(usable);
    }
    onChange(ready);
    setReading(false);
  }

  return (
    <div className={styles.picker}>
      <label className={ui.field}>
        {label}
        <input
          type="file"
          multiple
          accept="image/jpeg,image/png,image/webp,.pdf,.docx"
          disabled={disabled || reading}
          onChange={(event) => {
            add([...(event.target.files ?? [])]);
            event.target.value = ""; // the same file can be chosen again
          }}
        />
        <span className={ui.small}>
          Photos, PDF or Word (.docx), up to {MOST_FILES} files. {note}
        </span>
      </label>
      {files.length > 0 && (
        <ul className={styles.chosen} aria-label="Chosen files">
          {files.map((file, index) => (
            <li key={index}>
              <span>{file.name}</span>
              <button
                type="button"
                className={ui.link}
                disabled={disabled || reading}
                aria-label={`Remove ${file.name}`}
                onClick={() => onChange(files.filter((_, place) => place !== index))}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
      {reading && <p role="status">Preparing your files…</p>}
      {problem && (
        <p role="alert" className={ui.problem}>
          {problem}
        </p>
      )}
    </div>
  );
}
