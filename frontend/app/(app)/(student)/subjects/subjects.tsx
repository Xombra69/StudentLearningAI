"use client";

import { useState, type SyntheticEvent } from "react";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { LibraryFile, Subject, SubjectDetail } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import SubjectCard from "./subject-card";

export default function Subjects() {
  const { request } = useSession();
  const subjects = useLoad<Subject[]>("/subjects");
  const files = useLoad<LibraryFile[]>("/files");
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
      const created = await request<SubjectDetail>("/subjects", "POST", { name });
      subjects.update((old) => [...old, created]);
      form.reset();
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  function replace(changed: Subject) {
    subjects.update((old) => old.map((s) => (s.id === changed.id ? changed : s)));
  }

  return (
    <>
      <h1 className={ui.title}>My subjects</h1>
      <p className={ui.lead}>
        A topic starts as Not started. It becomes Studied when a session is done, then Quizzed, and
        Mastered once your quiz results on it average 75% or more.
      </p>

      <form onSubmit={add} className={ui.row}>
        <label className={ui.field}>
          New subject
          <input name="name" required maxLength={100} autoComplete="off" />
        </label>
        <button type="submit" disabled={busy || !subjects.data} className={ui.primary}>
          {busy ? "Adding…" : "Add subject"}
        </button>
      </form>
      <p role="alert" className={ui.problem}>
        {error}
      </p>

      {subjects.data === null ? (
        subjects.error ? (
          <Problem text={subjects.error} onRetry={subjects.reload} />
        ) : (
          <p role="status">Loading your subjects…</p>
        )
      ) : subjects.data.length === 0 ? (
        <p className={ui.card}>You have no subjects yet. Add your first one above.</p>
      ) : (
        subjects.data.map((subject) => (
          <SubjectCard
            key={subject.id}
            subject={subject}
            files={files.data?.filter((f) => f.subject_id === subject.id).length ?? null}
            onChange={replace}
          />
        ))
      )}
    </>
  );
}
