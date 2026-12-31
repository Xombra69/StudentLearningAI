"use client";

import { useEffect, useState } from "react";
import type { HandInFile } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import styles from "./hand-in-files.module.css";
import ui from "./ui.module.css";

const isPhoto = (file: HandInFile) => file.kind === "jpg" || file.kind === "png";

function Photo({ path, name }: { path: string; name: string }) {
  const { request } = useSession();
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let made = "";
    let left = false;
    request<Blob>(path).then(
      (data) => {
        if (left) return;
        made = URL.createObjectURL(data);
        setUrl(made);
      },
      (problem) => !left && setError(explain(problem)),
    );
    return () => {
      left = true;
      URL.revokeObjectURL(made);
    };
  }, [path, request]);

  return (
    <figure>
      <figcaption>{name}</figcaption>
      {url ? (
        // eslint-disable-next-line @next/next/no-img-element -- a private file that only exists here
        <img src={url} alt={name} />
      ) : (
        <p role={error ? "alert" : "status"} className={error ? ui.problem : ui.small}>
          {error || "Loading the photo…"}
        </p>
      )}
    </figure>
  );
}

type Props = { files: HandInFile[]; label: string; from?: "hand-in-files" | "question-files" };

/** Files of an assignment: photos are shown, and a PDF or Word file is downloaded with a click. */
export default function HandInFiles({ files, label, from = "hand-in-files" }: Props) {
  const { request } = useSession();
  const [opening, setOpening] = useState("");
  const [error, setError] = useState("");
  const others = files.filter((file) => !isPhoto(file));
  const photos = files.filter(isPhoto);

  async function download(file: HandInFile) {
    setOpening(file.id);
    setError("");
    try {
      const url = URL.createObjectURL(await request<Blob>(`/${from}/${file.id}`));
      const link = document.createElement("a");
      link.href = url;
      link.download = file.name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (problem) {
      setError(explain(problem));
    }
    setOpening("");
  }

  return (
    <div role="group" aria-label={label}>
      {others.length > 0 && (
        <ul className={styles.files}>
          {others.map((file) => (
            <li key={file.id}>
              <button type="button" disabled={opening !== ""} onClick={() => download(file)}>
                {opening === file.id ? "Downloading…" : `Download ${file.name}`}
              </button>
            </li>
          ))}
        </ul>
      )}
      {error && (
        <p role="alert" className={ui.problem}>
          {error}
        </p>
      )}
      {photos.length > 0 && (
        <div className={styles.photos}>
          {photos.map((file) => (
            <Photo key={file.id} path={`/${from}/${file.id}`} name={file.name} />
          ))}
        </div>
      )}
    </div>
  );
}
