"use client";

import { useState, type ReactNode } from "react";
import ui from "./ui.module.css";

type Props = { title: ReactNode; keep?: boolean; children: ReactNode };

/** A part that opens, and only loads what it needs once it is open.
 * With `keep`, closing it only hides what is inside, so that nothing typed there is lost. */
export default function Section({ title, keep = false, children }: Props) {
  const [open, setOpen] = useState(false);
  return (
    <details className={ui.more} onToggle={(event) => setOpen(event.currentTarget.open || (keep && open))}>
      <summary>{title}</summary>
      {open && <div>{children}</div>}
    </details>
  );
}
