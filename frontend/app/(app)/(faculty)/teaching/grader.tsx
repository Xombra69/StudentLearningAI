"use client";

import { useEffect, useRef, useState, type SyntheticEvent } from "react";
import FilePages, { type Place } from "@/components/file-pages";
import ui from "@/components/ui.module.css";
import type { Annotation, HandInRegister, StudentHandIn, TaughtAssignment } from "@/lib/api";
import { dayAndTime } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { mayLeave, useUnsaved } from "@/lib/unsaved";
import styles from "./grader.module.css";

const TOOLS = [
  { kind: "tick", name: "✓ Tick" },
  { kind: "cross", name: "✗ Cross" },
  { kind: "note", name: "Note" },
  { kind: "pen", name: "Pen" },
] as const;
const ZOOMS = [100, 150, 200, 300]; // percent
const MOST_MARKS = 1000; // on one file
const MOST_BYTES = 800_000; // of all marks together. The server takes 1 MB

type Marks = Record<string, Annotation[]>; // by file

type Props = {
  assignment: TaughtAssignment;
  student: StudentHandIn;
  hasNext: boolean;
  onSaved: (register: HandInRegister) => void;
  onNext: () => void;
  onClose: () => void;
};

/** A window over the page with the work of one student: to mark, grade and submit. */
export default function Grader({ assignment, student, hasNext, onSaved, onNext, onClose }: Props) {
  const { request } = useSession();
  const dialog = useRef<HTMLDialogElement>(null);
  // As they were when the window opened. Submitting checks that they are still the same
  const [files] = useState(student.files ?? []);
  const [marked, setMarked] = useState<Marks>(() =>
    Object.fromEntries(files.map((file) => [file.id, file.annotations ?? []])),
  );
  const [tool, setTool] = useState<Annotation["kind"]>("tick");
  const [added, setAdded] = useState<{ file: string; mark: Annotation }[]>([]); // for Undo
  const [note, setNote] = useState("");
  const [zoom, setZoom] = useState(0);
  const [handedIn, setHandedIn] = useState(files.length > 0 || student.handed_in !== false);
  const [points, setPoints] = useState(student.marks === null ? "" : String(student.marks));
  const [remarks, setRemarks] = useState(student.feedback);
  const [show, setShow] = useState(true);
  const [changed, setChanged] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });
  useUnsaved(changed);

  useEffect(() => {
    const box = dialog.current;
    box?.showModal();
    return () => box?.close();
  }, []);

  function edit(work: () => void) {
    work();
    setChanged(true);
    setMessage({ ok: true, text: "" });
  }

  function add(file: string, place: Place) {
    if (tool === "note" && !note.trim()) {
      return setMessage({ ok: false, text: "Type the note first, then click where it belongs." });
    }
    const mark = { ...place, kind: tool, text: tool === "note" ? note.trim() : "" };
    const size = new Blob([JSON.stringify(marked), JSON.stringify(mark)]).size;
    if (marked[file].length >= MOST_MARKS || size > MOST_BYTES) {
      return setMessage({ ok: false, text: "There is no room for more marks on this work." });
    }
    edit(() => setMarked((old) => ({ ...old, [file]: [...old[file], mark] })));
    setAdded((old) => [...old, { file, mark }]);
  }

  function remove(file: string, mark: Annotation) {
    edit(() => setMarked((old) => ({ ...old, [file]: old[file].filter((m) => m !== mark) })));
    setAdded((old) => old.filter((one) => one.mark !== mark));
  }

  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      const saved = await request<HandInRegister>(
        `/teaching/assignments/${assignment.id}/students/${student.id}`,
        "PUT",
        {
          handed_in: handedIn,
          marks: handedIn && points !== "" ? Number(points) : null,
          feedback: remarks.trim(),
          files: files.map((file) => ({ id: file.id, annotations: marked[file.id] })),
          published: show,
        },
      );
      setChanged(false);
      setMessage({
        ok: true,
        text: show ? "Submitted. The student can see it now." : "Saved. The student cannot see it yet.",
      });
      onSaved(saved);
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return (
    <dialog
      ref={dialog}
      className={styles.window}
      aria-labelledby="grader-title"
      onCancel={(event) => {
        event.preventDefault(); // Escape asks first, like the button
        if (mayLeave()) onClose();
      }}
    >
      <header className={styles.head}>
        <div>
          <h2 id="grader-title">{student.name}</h2>
          <p className={ui.small}>
            {[
              student.roll_number,
              assignment.title,
              student.handed_in_at && `handed in on ${dayAndTime(student.handed_in_at)}`,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
        <button type="button" autoFocus className={ui.button} onClick={() => mayLeave() && onClose()}>
          Close
        </button>
      </header>

      <div className={styles.work} tabIndex={0} role="region" aria-label="Work">
        {files.length === 0 ? (
          <p>No files here. If this student gave you the work on paper, you can still grade it.</p>
        ) : (
          <div style={{ width: `${ZOOMS[zoom]}%` }}>
            {files.map((file) => (
              <FilePages
                key={file.id}
                file={file}
                marks={marked[file.id]}
                onAdd={(place) => add(file.id, place)}
                pen={tool === "pen"}
                onRemove={(mark) => remove(file.id, mark)}
              />
            ))}
          </div>
        )}
      </div>

      <form className={styles.grade} onSubmit={submit}>
        {files.length > 0 && (
          <>
            <fieldset className={ui.chips}>
              <legend>Mark the page with a</legend>
              {TOOLS.map(({ kind, name }) => (
                <label key={kind}>
                  <input type="radio" name="tool" checked={tool === kind} onChange={() => setTool(kind)} />
                  {name}
                </label>
              ))}
            </fieldset>
            {tool === "note" && (
              <label className={ui.field}>
                Text of the note
                <input value={note} maxLength={300} autoComplete="off" onChange={(event) => setNote(event.target.value)} />
              </label>
            )}
            <p className={ui.small}>
              {tool === "pen" ? "Hold and draw on the page." : "Click where it belongs."} Click a mark to
              remove it.
            </p>
            <div className={ui.row}>
              <button
                type="button"
                className={ui.button}
                disabled={added.length === 0 || busy}
                onClick={() => remove(added[added.length - 1].file, added[added.length - 1].mark)}
              >
                Undo
              </button>
              <button type="button" className={ui.button} disabled={zoom === 0} onClick={() => setZoom(zoom - 1)}>
                Zoom out
              </button>
              <button
                type="button"
                className={ui.button}
                disabled={zoom === ZOOMS.length - 1}
                onClick={() => setZoom(zoom + 1)}
              >
                Zoom in
              </button>
            </div>
          </>
        )}
        {files.length === 0 && (
          <label className={ui.field}>
            Hand-in
            <select
              value={handedIn ? "yes" : "no"}
              disabled={busy}
              onChange={(event) => edit(() => setHandedIn(event.target.value === "yes"))}
            >
              <option value="yes">Handed in on paper</option>
              <option value="no">Not handed in</option>
            </select>
          </label>
        )}
        {assignment.max_marks !== null && handedIn && (
          <label className={ui.field}>
            Marks out of {assignment.max_marks}
            <input
              type="number"
              min={0}
              max={assignment.max_marks}
              step={0.25}
              value={points}
              disabled={busy}
              onChange={(event) => edit(() => setPoints(event.target.value))}
            />
          </label>
        )}
        <label className={ui.field}>
          Remarks (optional)
          <textarea
            rows={4}
            maxLength={2000}
            value={remarks}
            disabled={busy}
            onChange={(event) => edit(() => setRemarks(event.target.value))}
          />
        </label>
        <label className={styles.show}>
          <input
            type="checkbox"
            checked={show}
            disabled={busy}
            onChange={(event) => edit(() => setShow(event.target.checked))}
          />
          Show it to the student now
        </label>
        <div className={ui.row}>
          <button type="submit" className={ui.primary} disabled={busy}>
            {busy ? "Submitting…" : "Submit grade"}
          </button>
          {hasNext && (
            <button type="button" className={ui.button} disabled={busy} onClick={() => mayLeave() && onNext()}>
              Next student
            </button>
          )}
        </div>
        <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
          {message.text}
        </p>
      </form>
    </dialog>
  );
}
