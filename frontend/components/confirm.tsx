"use client";

import { useState } from "react";
import ui from "./ui.module.css";

type Props = { label: string; question: string; yes: string; busy: boolean; onYes: () => void };

/** A button for something that cannot be undone. It asks before doing it. */
export default function Confirm({ label, question, yes, busy, onYes }: Props) {
  const [asking, setAsking] = useState(false);
  if (!asking) {
    return (
      <button type="button" className={ui.button} disabled={busy} onClick={() => setAsking(true)}>
        {label}
      </button>
    );
  }
  return (
    <div role="group" aria-label={label}>
      <p>{question}</p>
      <div className={ui.row}>
        <button type="button" autoFocus className={ui.button} onClick={() => setAsking(false)}>
          Cancel
        </button>
        <button type="button" className={ui.danger} disabled={busy} onClick={onYes}>
          {busy ? "Please wait…" : yes}
        </button>
      </div>
    </div>
  );
}
