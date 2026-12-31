"use client";

import { useRef, useState } from "react";
import type { Highlight, Note, NotesDraft } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import Confirm from "./confirm";
import NoteText from "./note-text";
import styles from "./notes.module.css";
import { Problem } from "./ui";
import ui from "./ui.module.css";

function Download({ title, content }: { title: string; content: string }) {
  function download() {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([content], { type: "text/markdown" }));
    // Letters (with their vowel signs), numbers and a few safe signs
    link.download = `${title.replace(/[^\p{L}\p{M}\p{N} _-]/gu, "").trim() || "notes"}.md`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
  }
  return (
    <button type="button" onClick={download} className={ui.button}>
      Download
    </button>
  );
}

type DraftProps = { draft: NotesDraft; subjectId: number; onSaved: (note: Note) => void; onDiscard: () => void };

/** Notes that were just written. They are only kept if the student saves them. */
export function DraftNote({ draft, subjectId, onSaved, onDiscard }: DraftProps) {
  const { request } = useSession();
  const [marks, setMarks] = useState<Highlight[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const saved = useRef<Note | null>(null);

  async function save() {
    setBusy(true);
    setError("");
    try {
      // If only the highlights failed last time, the note is not saved twice
      saved.current ??= await request<Note>("/notes", "POST", {
        title: draft.title,
        content: draft.content,
        subject_id: subjectId,
      });
      if (marks.length > 0) {
        await request(`/notes/${saved.current.id}/highlights`, "PUT", { highlights: marks });
      }
      onSaved(saved.current);
    } catch (problem) {
      setError(explain(problem));
      setBusy(false);
    }
  }

  return (
    <section className={ui.card} aria-label="New notes">
      <h2>{draft.title}</h2>
      <p className={ui.small}>These notes aren&apos;t saved yet.</p>
      {draft.truncated && (
        <p className={ui.problem}>
          The material was long, so only the first part is covered. Focus on one topic to get notes
          on the rest.
        </p>
      )}
      <NoteText content={draft.content} marks={marks} onMark={setMarks} />
      <div className={styles.buttons}>
        <button type="button" disabled={busy} onClick={save} className={ui.primary}>
          {busy ? "Saving…" : "Save notes"}
        </button>
        <Download title={draft.title} content={draft.content} />
        <Confirm
          label="Discard"
          question="Discard these notes? They can't be brought back."
          yes="Discard"
          busy={busy}
          onYes={onDiscard}
        />
      </div>
      <p role="alert" className={ui.problem}>
        {error}
      </p>
    </section>
  );
}

/** One saved note. Every highlight is saved straight away. */
export function SavedNote({ id, onDeleted }: { id: number; onDeleted?: () => void }) {
  const { request } = useSession();
  const { data, error, reload, update } = useLoad<Note>(`/notes/${id}`);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });
  const wanted = useRef<Highlight[] | null>(null);
  const saving = useRef(false);

  async function change(highlights: Highlight[]) {
    update((old) => ({ ...old, highlights }));
    wanted.current = highlights;
    if (saving.current) return; // the loop below picks it up, so they are saved in order
    saving.current = true;
    setMessage({ ok: true, text: "Saving…" });
    try {
      while (wanted.current) {
        const next: Highlight[] = wanted.current;
        wanted.current = null;
        await request(`/notes/${id}/highlights`, "PUT", { highlights: next });
      }
      setMessage({ ok: true, text: "Highlights saved." });
    } catch (problem) {
      wanted.current = null;
      setMessage({ ok: false, text: `Your last highlight wasn't saved. ${explain(problem)}` });
      reload();
    }
    saving.current = false;
  }

  async function remove() {
    setBusy(true);
    try {
      await request(`/notes/${id}`, "DELETE");
      onDeleted?.();
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
      setBusy(false);
    }
  }

  if (!data) {
    if (error) return <Problem text={error} onRetry={reload} />;
    return <p role="status">Loading your notes…</p>;
  }
  return (
    <section className={ui.card} aria-label="Notes">
      <h2>{data.title}</h2>
      <NoteText content={data.content} marks={data.highlights} onMark={change} />
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.small : ui.problem}>
        {message.text}
      </p>
      <div className={styles.buttons}>
        <Download title={data.title} content={data.content} />
        {onDeleted && (
          <Confirm
            label="Delete"
            question={`Delete "${data.title}"? This can't be undone.`}
            yes="Delete"
            busy={busy}
            onYes={remove}
          />
        )}
      </div>
    </section>
  );
}

export function writingText(job: { waiting: boolean; step: number | null; steps: number | null }) {
  if (job.waiting) return "Waiting for the study server…";
  if (job.step && job.steps) return `Writing part ${job.step} of ${job.steps}…`;
  return "Writing your notes. This can take up to a minute or two.";
}
