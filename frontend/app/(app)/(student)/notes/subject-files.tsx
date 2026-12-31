import { Row, Rows } from "@/components/row";
import type { LibraryFile, Subject } from "@/lib/api";

const KINDS: Record<string, string> = { pdf: "PDF", docx: "Word", txt: "Text", md: "Markdown" };

export function aboutFile(file: LibraryFile) {
  const kb = Math.max(1, Math.round(file.size / 1024));
  return `${KINDS[file.kind] ?? file.kind}, ${kb < 1024 ? `${kb} KB` : `${(kb / 1024).toFixed(1)} MB`}`;
}

export default function SubjectFiles({ subject, files }: { subject: Subject; files: LibraryFile[] }) {
  return (
    <Rows label="Files">
      {files.map((file) => (
        <Row
          key={file.name}
          href={`/notes?${new URLSearchParams({ subject: String(subject.id), file: file.name })}`}
          name={file.name}
          about={aboutFile(file)}
        />
      ))}
    </Rows>
  );
}
