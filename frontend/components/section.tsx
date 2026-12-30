"use client";

import { useState, type ReactNode } from "react";
import ui from "./ui.module.css";

type Props = { title: ReactNode; keep?: boolean; start?: boolean; children: ReactNode };

/** A part that opens, and only loads what it needs once it is open.
 * With `keep`, closing it only hides what is inside, so that nothing typed there is lost.
 * With `start`, it is open from the beginning. */
export default function Section({ title, keep = false, start = false, children }: Props) {
  const [open, setOpen] = useState(start);
  const [used, setUsed] = useState(start);

  function toggle(isOpen: boolean) {
    setOpen(isOpen);
    if (isOpen) setUsed(true);
  }

  return (
    <details className={ui.more} open={open} onToggle={(event) => toggle(event.currentTarget.open)}>
      <summary>{title}</summary>
      {(open || (keep && used)) && <div>{children}</div>}
    </details>
  );
}
