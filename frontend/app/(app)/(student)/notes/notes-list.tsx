import { Row, Rows } from "@/components/row";
import type { NoteSummary } from "@/lib/api";
import { fromUtc } from "@/lib/dates";

export default function NotesList({ notes }: { notes: NoteSummary[] }) {
  return (
    <Rows>
      {notes.map((note) => (
        <Row key={note.id} href={`/notes?id=${note.id}`} name={note.title} about={fromUtc(note.created_at)} />
      ))}
    </Rows>
  );
}
