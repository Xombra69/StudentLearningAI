"use client";

import { useState } from "react";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import FilePicker, { MOST_FILES } from "@/components/file-picker";
import HandInFiles from "@/components/hand-in-files";
import ui from "@/components/ui.module.css";
import type { TaughtAssignment, TaughtCourse } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useUnsaved } from "@/lib/unsaved";

type Props = { assignment: TaughtAssignment; onChange: (course: TaughtCourse) => void };

/** The questions of an assignment, as the students see them. */
export default function QuestionFiles({ assignment, onChange }: Props) {
  const { request } = useSession();
  const [chosen, setChosen] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });
  const files = assignment.question_files ?? [];
  useUnsaved(chosen.length > 0);

  async function run(path: string, method: string, done: string, body?: FormData) {
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      onChange(await request<TaughtCourse>(path, method, body));
      if (body) setChosen([]);
      setMessage({ ok: true, text: done });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  function add() {
    const upload = new FormData();
    for (const file of chosen) upload.append("files", file);
    run(`/teaching/assignments/${assignment.id}/files`, "POST", "Added. Students can see them now.", upload);
  }

  return (
    <div className={admin.space}>
      {files.map((file) => (
        <div key={file.id} className={admin.edit}>
          <HandInFiles files={[file]} label={file.name} from="question-files" />
          <Confirm
            label="Remove this file"
            question={`Remove ${file.name}? Students can no longer open it.`}
            yes="Remove"
            busy={busy}
            onYes={() => run(`/teaching/question-files/${file.id}`, "DELETE", "Removed.")}
          />
        </div>
      ))}
      {files.length < MOST_FILES && (
        <FilePicker label="Add question files" files={chosen} disabled={busy} onChange={setChosen} />
      )}
      {chosen.length > 0 && (
        <div>
          <button type="button" className={ui.primary} disabled={busy} onClick={add}>
            {busy ? "Adding…" : `Add ${plural(chosen.length, "file")}`}
          </button>
        </div>
      )}
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </div>
  );
}
