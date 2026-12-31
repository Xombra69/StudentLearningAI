"use client";

import { useEffect, useRef, type ReactNode } from "react";
import styles from "./dropdown.module.css";

type Props = {
  path: string;
  button: ReactNode;
  buttonClass?: string;
  children: ReactNode;
};

/** A small panel under a button. Escape, a click elsewhere or another page closes it. */
export default function Dropdown({ path, button, buttonClass, children }: Props) {
  const box = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    function outside(event: PointerEvent) {
      if (box.current && !box.current.contains(event.target as Node)) box.current.open = false;
    }
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, []);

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
