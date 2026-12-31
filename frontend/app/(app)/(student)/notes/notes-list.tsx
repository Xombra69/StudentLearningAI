import Link from "next/link";
import ui from "@/components/ui.module.css";
import type { NoteSummary } from "@/lib/api";
import { fromUtc } from "@/lib/dates";
import styles from "./notes-page.module.css";

export default function NotesList({ notes }: { notes: NoteSummary[] }) {
  return (
    <ul className={styles.list}>
      {notes.map((note) => (
        <li key={note.id}>
          <Link href={`/notes?id=${note.id}`}>{note.title}</Link>
          <span className={ui.small}>{fromUtc(note.created_at)}</span>
        </li>
      ))}
    </ul>
  );
}
