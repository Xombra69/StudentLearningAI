"use client";

import { useEffect, useRef, useState, type MouseEvent } from "react";
import type { Annotation, HandInFile } from "@/lib/api";
import { openDocument, type Opened, type Sheet } from "@/lib/documents";
import { explain, useSession } from "@/lib/session";
import styles from "./file-pages.module.css";
import ui from "./ui.module.css";

const SIGNS = { tick: "✓", cross: "✗", note: "" };
const NAMES = { tick: "Tick", cross: "Cross", note: "Note" };

type Place = Pick<Annotation, "page" | "x" | "y">;
type PageProps = {
  sheet: Sheet;
  number: number;
  marks: Annotation[];
  onAdd?: (place: Place) => void;
  onRemove?: (mark: Annotation) => void;
};

function Page({ sheet, number, marks, onAdd, onRemove }: PageProps) {
  const box = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);

  useEffect(() => {
    const watch = new IntersectionObserver(([entry]) => setNear(entry.isIntersecting), { rootMargin: "800px" });
    watch.observe(box.current!);
    return () => watch.disconnect();
  }, []);

  // Pages far away are forgotten again, so that a long document does not fill the memory.
  // Word pages stay, because their height is only known while they are shown
  const [seen, setSeen] = useState(false);
  if (near && !seen) setSeen(true);
  const shown = sheet.ratio === null ? seen : near;
  useEffect(() => {
    if (!shown) return;
    const place = box.current!;
    let left = false;
    let stop = () => {};
    sheet.show(place).then((end) => {
      if (left) end();
      else stop = end;
    });
    return () => {
      left = true;
      stop();
      place.replaceChildren();
    };
  }, [sheet, shown]);

  function add(event: MouseEvent<HTMLDivElement>) {
    const area = event.currentTarget.getBoundingClientRect();
    onAdd?.({
      page: number,
      x: Math.min(1, Math.max(0, (event.clientX - area.left) / area.width)),
      y: Math.min(1, Math.max(0, (event.clientY - area.top) / area.height)),
    });
  }

  return (
    <div className={styles.page}>
      <div ref={box} className={styles.paper} style={{ aspectRatio: sheet.ratio ?? undefined }} />
      <div className={onAdd ? styles.markable : styles.marks} onClick={onAdd && add}>
        {marks.map((mark, index) => {
          const look = {
            className: `${styles.mark} ${styles[mark.kind]}`,
            style: { left: `${mark.x * 100}%`, top: `${mark.y * 100}%`, maxWidth: `${(1 - mark.x) * 100}%` },
          };
          const text = mark.kind === "note" ? mark.text : SIGNS[mark.kind];
          return onRemove ? (
            <button
              key={index}
              type="button"
              {...look}
              aria-label={`Remove: ${NAMES[mark.kind]} ${mark.text} on page ${number + 1}`}
              title="Click to remove"
              onClick={(event) => {
                event.stopPropagation();
                onRemove(mark);
              }}
            >
              {text}
            </button>
          ) : (
            <span key={index} {...look} role="img" aria-label={`${NAMES[mark.kind]} ${mark.text}`}>
              {text}
            </span>
          );
        })}
      </div>
    </div>
  );
}

type Props = {
  file: HandInFile;
  marks: Annotation[];
  onAdd?: (place: Place) => void;
  onRemove?: (mark: Annotation) => void;
};

/** A handed-in file with its pages on the screen, and the marks of the teacher on top. */
export default function FilePages({ file, marks, onAdd, onRemove }: Props) {
  const { request } = useSession();
  const [data, setData] = useState<Blob | null>(null);
  const [opened, setOpened] = useState<Opened | null>(null);
  const [error, setError] = useState("");
  const { id, kind } = file;

  useEffect(() => {
    let left = false;
    let mine: Opened | null = null;
    (async () => {
      let blob: Blob;
      try {
        blob = await request<Blob>(`/hand-in-files/${id}`);
      } catch (problem) {
        if (!left) setError(explain(problem));
        return;
      }
      if (left) return;
      setData(blob);
      try {
        mine = await openDocument(kind, blob);
        if (left) mine.close();
        else setOpened(mine);
      } catch {
        if (!left) setError("This file cannot be shown here. It may be damaged or have a password. Download it instead.");
      }
    })();
    return () => {
      left = true;
      mine?.close();
    };
  }, [id, kind, request]);

  function download() {
    const url = URL.createObjectURL(data!);
    const link = document.createElement("a");
    link.href = url;
    link.download = file.name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  }

  return (
    <section className={styles.file} aria-label={file.name}>
      <div className={styles.name}>
        <strong>{file.name}</strong>
        {data && (
          <button type="button" className={ui.link} onClick={download}>
            Download
          </button>
        )}
      </div>
      {error ? (
        <p role="alert" className={ui.problem}>
          {error}
        </p>
      ) : opened ? (
        opened.sheets.map((sheet, number) => (
          <Page
            key={number}
            sheet={sheet}
            number={number}
            marks={marks.filter((mark) => mark.page === number)}
            onAdd={onAdd}
            onRemove={onRemove}
          />
        ))
      ) : (
        <p role="status">Opening the file…</p>
      )}
    </section>
  );
}
