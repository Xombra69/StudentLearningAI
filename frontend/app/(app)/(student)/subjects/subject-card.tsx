"use client";

import Link from "next/link";
import { useState, type SyntheticEvent } from "react";
import { Stats } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Subject, SubjectDetail } from "@/lib/api";
import { dayAndTime, plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { quizLink } from "@/lib/links";
import { useLoad } from "@/lib/use-load";
import PlanForm from "./plan-form";
import styles from "./subjects.module.css";

function ExamBadge({ exam }: { exam: Subject["exam"] }) {
  const text = {
    none: "No exam date",
    passed: "Exam passed",
    today: "Exam today",
    ahead: `Exam in ${plural(exam.days ?? 0, "day")}`,
  }[exam.state];
  const color = { high: ui.bad, medium: "", low: ui.good }[exam.urgency ?? "medium"];
  return <span className={`${ui.badge} ${color}`}>{text}</span>;
}

function Topics({ subjectId }: { subjectId: number }) {
  const { data, error } = useLoad<SubjectDetail>(`/subjects/${subjectId}`);
  if (!data) return <p role="status">{error || "Loading the topics…"}</p>;
  return (
    <ul className={styles.topics}>
      {data.topics.map((topic) => (
        <li key={`${topic.task}/${topic.topic}`}>
          <span>
            {topic.topic}
            <small>
              {topic.task}
              {topic.percent !== null && ` · quiz ${topic.percent}%`}
            </small>
          </span>
          <span className={styles.status}>
            <span className={`${ui.badge} ${topic.status === "Mastered" ? ui.good : ""}`}>
              {topic.status}
            </span>
            <Link href={quizLink(topic.topic, subjectId)} aria-label={`Quiz on ${topic.topic}`}>
              Quiz
            </Link>
          </span>
        </li>
      ))}
    </ul>
  );
}

type Props = { subject: Subject; files: number | null; onChange: (subject: Subject) => void };

function Details({ subject, onChange }: Omit<Props, "files">) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function save(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      onChange(
        await request<SubjectDetail>(`/subjects/${subject.id}`, "PATCH", {
          name: String(data.get("name")).trim(),
          exam_date: data.get("exam") || null,
        }),
      );
      setMessage({ ok: true, text: "Saved." });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return (
    <form onSubmit={save} className={styles.form}>
      <label className={ui.field}>
        Name
        <input name="name" defaultValue={subject.name} required maxLength={100} autoComplete="off" />
      </label>
      <label className={ui.field}>
        Exam date
        <input key={subject.exam_date} name="exam" type="date" defaultValue={subject.exam_date ?? ""} />
      </label>
      <p className={ui.small}>To remove the exam date, empty the box and save.</p>
      <div className={ui.row}>
        <button type="submit" disabled={busy} className={ui.primary}>
          {busy ? "Saving…" : "Save"}
        </button>
      </div>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </form>
  );
}

/** A part that opens, and only loads what it needs once it is open. */
function Section({ title, children }: { title: string; children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <details className={ui.more} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>{title}</summary>
      {open && <div>{children}</div>}
    </details>
  );
}

export default function SubjectCard({ subject, files, onChange }: Props) {
  const { topics_total: total, topics_mastered: mastered } = subject;
  const percent = total ? Math.round((100 * mastered) / total) : 0;
  // The plan changes the topics, so its number makes an open list load again
  const [plans, setPlans] = useState(0);

  return (
    <section className={ui.card} aria-label={subject.name}>
      <div className={styles.head}>
        <h2>{subject.name}</h2>
        <ExamBadge exam={subject.exam} />
      </div>
      <Stats
        items={[
          { name: "Files", value: files ?? "–" },
          { name: "Topics mastered", value: `${mastered} / ${total}` },
          {
            name: "Quiz average",
            value: subject.quiz_average === null ? "–" : `${subject.quiz_average}%`,
          },
          {
            name: "Next session",
            value: subject.next_session ? dayAndTime(subject.next_session) : "–",
          },
        ]}
      />
      {total > 0 ? (
        <label className={styles.progress}>
          {percent}% of your study plan mastered
          <progress value={mastered} max={total} />
        </label>
      ) : (
        <p className={`${ui.small} ${styles.progress}`}>
          No study plan yet. Make one below.
        </p>
      )}
      {total > 0 && (
        <Section title={`Topics (${total})`}>
          <Topics key={plans} subjectId={subject.id} />
        </Section>
      )}
      <Section title={total > 0 ? "Make a new study plan" : "Make a study plan"}>
        <PlanForm
          subject={subject}
          hasFiles={Boolean(files)}
          onPlanned={(changed) => {
            onChange(changed);
            setPlans(plans + 1);
          }}
        />
      </Section>
      <Section title="Name and exam date">
        <Details subject={subject} onChange={onChange} />
      </Section>
    </section>
  );
}
