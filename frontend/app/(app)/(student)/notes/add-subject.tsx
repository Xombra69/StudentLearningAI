"use client";

import { useState, type SyntheticEvent } from "react";
import ui from "@/components/ui.module.css";
import type { Subject, SubjectDetail } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import styles from "./files.module.css";

export default function AddSubject({ onAdded }: { onAdded: (subject: Subject) => void }) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function add(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const name = String(new FormData(form).get("name")).trim();
    if (!name) return;
    setBusy(true);
    setError("");
    try {
      onAdded(await request<SubjectDetail>("/subjects", "POST", { name }));
      form.reset();
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  return (
    <section className={ui.card} aria-label="Add subject">
      <h2>Add subject</h2>
      <form onSubmit={add} className={styles.form}>
        <label className={ui.field}>
          Name
          <input name="name" required maxLength={100} autoComplete="off" />
        </label>
        <p role="alert" className={ui.problem}>
          {error}
        </p>
        <div className={ui.row}>
          <button type="submit" disabled={busy} className={ui.primary}>
            {busy ? "Adding…" : "Add subject"}
          </button>
        </div>
      </form>
    </section>
  );
}
