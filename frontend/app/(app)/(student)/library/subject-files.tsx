"use client";

import { useState, type SyntheticEvent } from "react";
import Confirm from "@/components/confirm";
import ui from "@/components/ui.module.css";
import type { LibraryFile, Subject } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import styles from "./library.module.css";

const KINDS: Record<string, string> = { pdf: "PDF", docx: "Word", txt: "Text", md: "Markdown" };

function sizeOf(bytes: number) {
  const kb = Math.max(1, Math.round(bytes / 1024));
  return kb < 1024 ? `${kb} KB` : `${(kb / 1024).toFixed(1)} MB`;
}

type Props = { subject: Subject; files: LibraryFile[]; others: Subject[]; onChange: () => void };

function FileRow({ file, subject, others, onChange }: Omit<Props, "files"> & { file: LibraryFile }) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const address = `/subjects/${subject.id}/files/${encodeURIComponent(file.name)}`;

  async function act(path: string, method: string, body?: unknown) {
    setBusy(true);
    setError("");
    try {
      await request(path, method, body);
      onChange();
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  function move(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const target = Number(new FormData(event.currentTarget).get("to"));
    act(`${address}/move`, "POST", { to_subject_id: target });
  }

  return (
    <li>
      <p className={styles.name}>{file.name}</p>
      <p className={ui.small}>
        {KINDS[file.kind] ?? file.kind}, {sizeOf(file.size)}
      </p>
      <details className={styles.actions}>
        <summary aria-label={`Move or remove ${file.name}`}>Move or remove</summary>
        <div className={styles.form}>
          {others.length > 0 && (
            <form onSubmit={move} className={ui.row}>
              <label className={ui.field}>
                Move to
                <select name="to">
                  {others.map((other) => (
                    <option key={other.id} value={other.id}>
                      {other.name}
                    </option>
                  ))}
                </select>
              </label>
              <button type="submit" disabled={busy} className={ui.button}>
                Move
              </button>
            </form>
          )}
          <Confirm
            label="Remove this file"
            question={`Remove ${file.name} from your library? This can't be undone.`}
            yes="Remove"
            busy={busy}
            onYes={() => act(address, "DELETE")}
          />
          <p role="alert" className={ui.problem}>
            {error}
          </p>
        </div>
      </details>
    </li>
  );
}

export default function SubjectFiles({ subject, files, others, onChange }: Props) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    setBusy(true);
    setError("");
    try {
      await request(`/subjects/${subject.id}`, "DELETE");
      onChange();
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  return (
    <section className={ui.card} aria-label={subject.name}>
      <h2>{subject.name}</h2>
      {files.length > 0 ? (
        <ul className={styles.files}>
          {files.map((file) => (
            <FileRow
              key={file.name}
              file={file}
              subject={subject}
              others={others}
              onChange={onChange}
            />
          ))}
        </ul>
      ) : (
        <p className={ui.small}>No files yet.</p>
      )}
      <details className={ui.more}>
        <summary>Delete this subject</summary>
        <div>
          <Confirm
            label={`Delete ${subject.name}`}
            question={`Delete ${subject.name}${
              files.length ? ` and its ${plural(files.length, "file")}` : ""
            }? This can't be undone. Your tasks and quiz history are kept.`}
            yes="Delete"
            busy={busy}
            onYes={remove}
          />
          <p role="alert" className={ui.problem}>
            {error}
          </p>
        </div>
      </details>
    </section>
  );
}
