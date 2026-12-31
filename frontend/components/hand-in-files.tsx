"use client";

import { useEffect, useRef, useState } from "react";
import type { HandInFile } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import styles from "./hand-in-files.module.css";
import ui from "./ui.module.css";

/** Files of an assignment. A photo opens on the page, anything else is downloaded. */
export default function HandInFiles({ files, label }: { files: HandInFile[]; label: string }) {
  const { request } = useSession();
  const dialog = useRef<HTMLDialogElement>(null);
  const [photo, setPhoto] = useState<{ name: string; url: string } | null>(null);
  const [opening, setOpening] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!photo) return;
    const box = dialog.current;
    box?.showModal();
    return () => {
      box?.close();
      URL.revokeObjectURL(photo.url);
    };
  }, [photo]);

  async function open(file: HandInFile) {
    setOpening(file.id);
    setError("");
    try {
      const url = URL.createObjectURL(await request<Blob>(`/hand-in-files/${file.id}`));
      if (file.kind === "jpg" || file.kind === "png") {
        setPhoto({ name: file.name, url });
      } else {
        const link = document.createElement("a");
        link.href = url;
        link.download = file.name;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 60_000);
      }
    } catch (problem) {
      setError(explain(problem));
    }
    setOpening("");
  }

  return (
    <>
      <ul className={styles.files} aria-label={label}>
        {files.map((file) => (
          <li key={file.id}>
            <button type="button" disabled={opening !== ""} onClick={() => open(file)}>
              {opening === file.id ? "Opening…" : file.name}
            </button>
          </li>
        ))}
      </ul>
      {error && (
        <p role="alert" className={ui.problem}>
          {error}
        </p>
      )}
      {photo && (
        <dialog ref={dialog} className={styles.viewer} aria-label={photo.name} onClose={() => setPhoto(null)}>
          <button type="button" autoFocus className={ui.button} onClick={() => dialog.current?.close()}>
            Close
          </button>
          {/* eslint-disable-next-line @next/next/no-img-element -- a private file that only exists here */}
          <img src={photo.url} alt={photo.name} />
        </dialog>
      )}
    </>
  );
}
