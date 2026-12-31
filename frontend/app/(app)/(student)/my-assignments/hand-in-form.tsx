"use client";

import { useState } from "react";
import ui from "@/components/ui.module.css";
import type { MyCourse } from "@/lib/api";
import { plural } from "@/lib/dates";
import { smaller } from "@/lib/photos";
import { explain, useSession } from "@/lib/session";
import { useUnsaved } from "@/lib/unsaved";
import styles from "./my-assignments.module.css";

const MB = 1024 * 1024;
const MOST_FILES = 10;
const MOST_TOGETHER = 25 * MB;

type Props = { assignmentId: number; again: boolean; onSent: (courses: MyCourse[]) => void };

/** Photos, PDF or Word files. Photos can be added one after the other, such as page by page. */
export default function HandInForm({ assignmentId, again, onSent }: Props) {
  const { request } = useSession();
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState({ ok: true, text: "" });
  useUnsaved(files.length > 0);

  async function add(chosen: File[]) {
    setBusy("Preparing your files…");
    setMessage({ ok: true, text: "" });
    const ready = [...files];
    let problem = "";
    for (const file of chosen) {
      const isPhoto = file.type.startsWith("image/");
      const usable = isPhoto ? await smaller(file) : /\.(pdf|docx)$/i.test(file.name) ? file : null;
      if (!usable) {
        problem = isPhoto
          ? `${file.name} could not be read. Save it as a JPG first.`
          : `${file.name}: use a photo, a PDF or a Word (.docx) file.`;
      } else if (usable.size > 10 * MB) problem = `${file.name} is larger than 10 MB.`;
      else if (ready.length === MOST_FILES) problem = `Hand in up to ${MOST_FILES} files.`;
      else if (ready.reduce((sum, f) => sum + f.size, usable.size) > MOST_TOGETHER)
        problem = "Together these files are too large. The limit is 25 MB.";
      else ready.push(usable);
    }
    setFiles(ready);
    setMessage({ ok: false, text: problem });
    setBusy("");
  }

  async function send() {
    setBusy("Handing in…");
    setMessage({ ok: true, text: "" });
    try {
      const upload = new FormData();
      for (const file of files) upload.append("files", file);
      onSent(await request<MyCourse[]>(`/assignments/${assignmentId}/files`, "POST", upload));
      setFiles([]);
      setMessage({ ok: true, text: "Handed in. Your faculty can open your files now." });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy("");
  }

  return (
    <div className={styles.form}>
      <label className={ui.field}>
        {again ? "Hand in other files instead" : "Add your files"}
        <input
          type="file"
          multiple
          accept="image/jpeg,image/png,image/webp,.pdf,.docx"
          disabled={busy !== ""}
          onChange={(event) => {
            add([...(event.target.files ?? [])]);
            event.target.value = ""; // the same file can be chosen again
          }}
        />
        <span className={ui.small}>
          Photos, PDF or Word (.docx), up to {MOST_FILES} files.
          {again && " They replace everything you handed in before."}
        </span>
      </label>
      {files.length > 0 && (
        <ul className={styles.chosen} aria-label="Files to hand in">
          {files.map((file, index) => (
            <li key={index}>
              <span>{file.name}</span>
              <button
                type="button"
                className={ui.link}
                disabled={busy !== ""}
                aria-label={`Remove ${file.name}`}
                onClick={() => setFiles(files.filter((_, place) => place !== index))}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
      {files.length > 0 && (
        <div>
          <button type="button" className={ui.primary} disabled={busy !== ""} onClick={send}>
            {busy || `Hand in ${plural(files.length, "file")}`}
          </button>
        </div>
      )}
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text || (files.length === 0 && busy)}
      </p>
    </div>
  );
}
