"use client";

import { useEffect, useRef, useState, type MouseEvent, type PointerEvent } from "react";
import type { Annotation, HandInFile } from "@/lib/api";
import { openDocument, type Opened, type Sheet } from "@/lib/documents";
import { saveFile } from "@/lib/download";
import { toPage, type Point } from "@/lib/pen";
import { explain, useSession } from "@/lib/session";
import styles from "./file-pages.module.css";
import ui from "./ui.module.css";

const SIGNS = { tick: "✓", cross: "✗", note: "", pen: "" };
const MOVED = 3; // pixels. Anything less is a click
const NAMES = { tick: "Tick", cross: "Cross", note: "Note", pen: "Pen line" };

export type Place = Pick<Annotation, "page" | "x" | "y" | "points">;

const path = (line: Point[]) => line.map(([x, y]) => `${x * 1000},${y * 1000}`).join(" ");
type PageProps = {
  sheet: Sheet;
  number: number;
  marks: Annotation[];
  pen?: boolean; // dragging draws, instead of a click adding something
  onAdd?: (place: Place) => void;
  onRemove?: (mark: Annotation) => void;
};

function Page({ sheet, number, marks, pen = false, onAdd, onRemove }: PageProps) {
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

  // The line that is being drawn. It goes straight to the screen, because that has to be fast
  const line = useRef<Point[]>([]);
  const drawn = useRef<SVGPolylineElement>(null);
  const dragged = useRef(false);

  function start(event: PointerEvent<HTMLDivElement>) {
    dragged.current = false;
    if (!event.isPrimary || event.button !== 0) return;
    const area = event.currentTarget.getBoundingClientRect();
    line.current = [[event.clientX - area.left, event.clientY - area.top]];
  }

  function draw(event: PointerEvent<HTMLDivElement>) {
    if (!event.isPrimary || line.current.length === 0) return;
    const area = event.currentTarget.getBoundingClientRect();
    const all = event.nativeEvent.getCoalescedEvents?.() ?? [];
    for (const one of all.length > 0 ? all : [event]) {
      line.current.push([one.clientX - area.left, one.clientY - area.top]);
    }
    if (!dragged.current) {
      const [x, y] = line.current[0];
      if (Math.hypot(event.clientX - area.left - x, event.clientY - area.top - y) < MOVED) return;
      dragged.current = true;
      event.currentTarget.setPointerCapture(event.pointerId); // also when it leaves the page
    }
    drawn.current!.setAttribute(
      "points",
      path(line.current.map(([x, y]) => [x / area.width, y / area.height])),
    );
  }

  function stop(event: PointerEvent<HTMLDivElement>, finished: boolean) {
    if (!event.isPrimary) return;
    if (finished && dragged.current && line.current.length > 1) {
      const area = event.currentTarget.getBoundingClientRect();
      const points = toPage(line.current, area.width, area.height);
      onAdd?.({ page: number, x: points[0][0], y: points[0][1], points });
    }
    line.current = [];
    drawn.current?.setAttribute("points", "");
  }

  const drawing = pen && {
    onPointerDown: start,
    onPointerMove: draw,
    onPointerUp: (event: PointerEvent<HTMLDivElement>) => stop(event, true),
    onPointerCancel: (event: PointerEvent<HTMLDivElement>) => stop(event, false),
  };

  function remove(mark: Annotation) {
    if (!(pen && dragged.current)) onRemove?.(mark); // a line that ends on a mark is not a click
  }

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
      <div
        className={`${onAdd ? styles.markable : styles.marks} ${pen ? styles.drawing : ""}`}
        onClick={onAdd && !pen ? add : undefined}
        {...drawing}
      >
        <svg className={styles.lines} viewBox="0 0 1000 1000" preserveAspectRatio="none">
          {marks.map((mark, index) =>
            mark.kind !== "pen" || !mark.points ? null : onRemove ? (
              <g
                key={index}
                role="button"
                tabIndex={0}
                className={styles.line}
                aria-label={`Remove: ${NAMES.pen} on page ${number + 1}`}
                onClick={(event) => {
                  event.stopPropagation();
                  remove(mark);
                }}
                onKeyDown={(event) => {
                  if (event.key !== "Enter" && event.key !== " ") return;
                  event.preventDefault();
                  onRemove(mark);
                }}
              >
                <title>Click to remove</title>
                <polyline points={path(mark.points)} className={styles.around} />
                <polyline points={path(mark.points)} />
              </g>
            ) : (
              <polyline key={index} points={path(mark.points)} role="img" aria-label={NAMES.pen} />
            ),
          )}
          <polyline ref={drawn} />
        </svg>
        {marks.map((mark, index) => {
          if (mark.kind === "pen") return null;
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
                remove(mark);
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
  pen?: boolean;
  onAdd?: (place: Place) => void;
  onRemove?: (mark: Annotation) => void;
};

/** A handed-in file with its pages on the screen, and the marks of the teacher on top. */
export default function FilePages({ file, marks, pen, onAdd, onRemove }: Props) {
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

  return (
    <section className={styles.file} aria-label={file.name}>
      <div className={styles.name}>
        <strong>{file.name}</strong>
        {data && (
          <button type="button" className={ui.link} onClick={() => saveFile(data, file.name)}>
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
            pen={pen}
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
