"use client";

import { useState } from "react";
import FilePicker from "@/components/file-picker";
import ui from "@/components/ui.module.css";
import type { MyCourse } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useUnsaved } from "@/lib/unsaved";
import styles from "./my-assignments.module.css";

type Props = { assignmentId: number; again: boolean; onSent: (courses: MyCourse[]) => void };

export default function HandInForm({ assignmentId, again, onSent }: Props) {
  const { request } = useSession();
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });
  useUnsaved(files.length > 0);

  async function send() {
    setBusy(true);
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
    setBusy(false);
  }

  return (
    <div className={styles.form}>
      <FilePicker
        label={again ? "Hand in other files instead" : "Add your files"}
        note={again ? "They replace everything you handed in before." : ""}
        files={files}
        disabled={busy}
        onChange={(chosen) => {
          setFiles(chosen);
          setMessage({ ok: true, text: "" });
        }}
      />
      {files.length > 0 && (
        <div>
          <button type="button" className={ui.primary} disabled={busy} onClick={send}>
            {busy ? "Handing in…" : `Hand in ${plural(files.length, "file")}`}
          </button>
        </div>
      )}
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </div>
  );
}
