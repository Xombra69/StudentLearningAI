"use client";

import { useState, type ReactNode } from "react";
import ui from "./ui.module.css";

type Props = { title: string; keep?: boolean; start?: boolean; children: ReactNode };

/** A button that shows a form, for something that is not needed on every visit.
 * With `keep`, closing it only hides what is inside, so that nothing typed there is lost.
 * With `start`, it is open and there is nothing to click. */
export default function Section({ title, keep = false, start = false, children }: Props) {
  const [open, setOpen] = useState(start);
  const [used, setUsed] = useState(start);
  return (
    <div className={ui.section}>
      {!(start && open) && (
        <button
          type="button"
          className={ui.button}
          aria-expanded={open}
          onClick={() => {
            setOpen(!open);
            setUsed(true);
          }}
        >
          {open ? "Close" : title}
        </button>
      )}
      {(open || (keep && used)) && <div hidden={!open}>{children}</div>}
    </div>
  );
}
