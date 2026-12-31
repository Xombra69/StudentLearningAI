"use client";

import { useRouter } from "next/navigation";
import { useState, type SyntheticEvent } from "react";
import Back from "@/components/back";
import Confirm from "@/components/confirm";
import ui from "@/components/ui.module.css";
import type { LibraryFile, Subject } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import styles from "./files.module.css";
import { aboutFile } from "./subject-files";

type Props = { subject: Subject; file?: LibraryFile; others: Subject[]; onChange: () => void };

/** One file of a subject: move it to another subject, or remove it. */
export default function FilePage({ subject, file, others, onChange }: Props) {
  const { request } = useSession();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const back = `/notes?subject=${subject.id}`;

  async function act(path: string, method: string, body?: unknown) {
    setBusy(true);
    setError("");
    try {
      await request(`/subjects/${subject.id}/files/${encodeURIComponent(file!.name)}${path}`, method, body);
      router.replace(back);
      onChange();
    } catch (problem) {
      setError(explain(problem));
      setBusy(false);
    }
  }

  function move(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    act("/move", "POST", { to_subject_id: Number(new FormData(event.currentTarget).get("to")) });
  }

  return (
    <>
      <Back href={back}>{subject.name}</Back>
      <h1 className={ui.title}>{file?.name ?? "File"}</h1>
      <p className={ui.lead}>{file ? aboutFile(file) : "This file is no longer in this subject."}</p>
      {file && others.length > 0 && (
        <section className={ui.card} aria-label="Move this file">
          <h2>Move to another subject</h2>
          <form onSubmit={move} className={`${ui.row} ${styles.form}`}>
            <label className={ui.field}>
              Subject
              <select name="to">
                {others.map((other) => (
                  <option key={other.id} value={other.id}>
                    {other.name}
                  </option>
                ))}
              </select>
            </label>
            <button type="submit" disabled={busy} className={ui.primary}>
              Move
            </button>
          </form>
        </section>
      )}
      {file && (
        <section className={ui.card} aria-label="Remove this file">
          <h2>Remove</h2>
          <Confirm
            label="Remove this file"
            question={`Remove ${file.name} from this subject? This can't be undone.`}
            yes="Remove"
            busy={busy}
            onYes={() => act("", "DELETE")}
          />
        </section>
      )}
      <p role="alert" className={ui.problem}>
        {error}
      </p>
    </>
  );
}
