"use client";

import { useRef, useState } from "react";
import type { Highlight } from "@/lib/api";
import { mark, showMarks, type Tool } from "@/lib/highlights";
import Markdown from "./markdown";
import styles from "./notes.module.css";
import ui from "./ui.module.css";

const TOOLS: { tool: Tool; name: string }[] = [
  { tool: "yellow", name: "Yellow" },
  { tool: "green", name: "Green" },
  { tool: "pink", name: "Pink" },
  { tool: "underline", name: "Underline" },
  { tool: "clear", name: "Clear" },
];

/** The selected characters of the note, counted from its beginning. */
function selected(root: HTMLElement) {
  const selection = window.getSelection();
  if (!selection || selection.rangeCount === 0 || selection.isCollapsed) return null;
  const range = selection.getRangeAt(0);
  if (!range.intersectsNode(root)) return null;
  const upTo = (node: Node, offset: number) => {
    const before = document.createRange();
    before.selectNodeContents(root);
    before.setEnd(node, offset);
    return before.toString().length;
  };
  const start = root.contains(range.startContainer)
    ? upTo(range.startContainer, range.startOffset)
    : 0;
  const end = root.contains(range.endContainer)
    ? upTo(range.endContainer, range.endOffset)
    : (root.textContent ?? "").length;
  return end > start ? { start, end } : null;
}

type Props = { content: string; marks: Highlight[]; onMark: (marks: Highlight[]) => void };

/** A note with tools to highlight it. The note itself never changes. */
export default function NoteText({ content, marks, onMark }: Props) {
  const root = useRef<HTMLDivElement>(null);
  const picked = useRef<ReturnType<typeof selected>>(null);
  const [hint, setHint] = useState(false);

  function use(tool: Tool) {
    const place = picked.current ?? (root.current && selected(root.current));
    picked.current = null;
    setHint(!place);
    if (!place) return;
    onMark(mark(marks, tool, place.start, place.end));
    window.getSelection()?.removeAllRanges();
  }

  return (
    <>
      <div
        role="group"
        aria-label="Highlight tools"
        className={styles.tools}
        // A phone drops the selection when a button is touched, so it is read just before
        onPointerDown={() => {
          picked.current = root.current && selected(root.current);
        }}
        onMouseDown={(event) => event.preventDefault()}
      >
        {TOOLS.map(({ tool, name }) => (
          <button key={tool} type="button" onClick={() => use(tool)} className={styles[tool]}>
            {name}
          </button>
        ))}
        <span role="status" className={ui.small}>
          {hint ? "Select some text in the notes first." : "Select text, then choose a tool."}
        </span>
      </div>
      <div ref={root} className={`${ui.text} ${styles.note}`}>
        <Markdown text={content} rehype={[[showMarks, { marks, classes: styles }]]} />
      </div>
    </>
  );
}
