"use client";

import { useRouter } from "next/navigation";
import Back from "@/components/back";
import ui from "@/components/ui.module.css";
import type { Subject } from "@/lib/api";
import ShareForm from "./share-form";
import SubjectSettings from "./subject-settings";

type Props = {
  subject: Subject;
  files: number;
  onSubject: (subject: Subject) => void;
  onReload: () => void;
};

/** What a student rarely needs: the name, the exam date, sharing and deleting. */
export default function SettingsPage({ subject, files, onSubject, onReload }: Props) {
  const router = useRouter();
  const title = subject.enrolled ? "Exam date" : "Name and exam date";
  return (
    <>
      <Back href={`/notes?subject=${subject.id}`}>{subject.name}</Back>
      <h1 className={ui.title}>Subject settings</h1>
      <section className={ui.card} aria-label={title}>
        <h2>{title}</h2>
        <SubjectSettings
          key={`${subject.name}/${subject.exam_date}`}
          subject={subject}
          files={files}
          onChange={onSubject}
          onDeleted={() => {
            onReload();
            router.replace("/notes");
          }}
        />
      </section>
      <section className={ui.card} aria-label="Share practice results">
        <h2>Share practice results</h2>
        <ShareForm subject={subject} onChange={onSubject} />
      </section>
    </>
  );
}
