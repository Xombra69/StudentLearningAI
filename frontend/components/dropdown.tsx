"use client";

import { useEffect, useRef, type ReactNode } from "react";
import styles from "./dropdown.module.css";

type Props = {
  path: string;
  button: ReactNode;
  buttonClass?: string;
  /** An event on the window that opens the panel, at its first text field. */
  openOn?: string;
  children: ReactNode;
};

/** A small panel under a button. Escape, a click elsewhere or another page closes it. */
export default function Dropdown({ path, button, buttonClass, openOn, children }: Props) {
  const box = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    function outside(event: PointerEvent) {
      if (box.current && !box.current.contains(event.target as Node)) box.current.open = false;
    }
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, []);

  useEffect(() => {
    if (!openOn) return;
    function open() {
      if (!box.current) return;
      box.current.open = true;
      const field = box.current.querySelector<HTMLElement>('input[type="number"]');
      (field ?? box.current.querySelector("summary"))?.focus();
    }
    window.addEventListener(openOn, open);
    return () => window.removeEventListener(openOn, open);
  }, [openOn]);

  const shownOn = useRef(path);
  useEffect(() => {
    if (shownOn.current === path) return;
    shownOn.current = path;
    if (box.current) box.current.open = false;
  }, [path]);

  return (
    <details
      ref={box}
      className={styles.dropdown}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !box.current?.open) return;
        box.current.open = false;
        box.current.querySelector("summary")?.focus();
      }}
      onBlur={(event) => {
        const next = event.relatedTarget;
        if (next && !event.currentTarget.contains(next)) event.currentTarget.open = false;
      }}
    >
      <summary className={buttonClass}>{button}</summary>
      {/* Can hold the focus, so that a click inside does not close it */}
      <div tabIndex={-1} className={styles.panel}>
        {children}
      </div>
    </details>
  );
}
