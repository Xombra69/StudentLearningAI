"use client";

import { useState, type ReactNode } from "react";
import ui from "./ui.module.css";

/** A part that opens, and only loads what it needs once it is open. */
export default function Section({ title, children }: { title: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <details className={ui.more} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>{title}</summary>
      {open && <div>{children}</div>}
    </details>
  );
}
