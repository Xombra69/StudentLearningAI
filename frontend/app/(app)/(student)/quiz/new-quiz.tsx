"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type SyntheticEvent } from "react";
import ui from "@/components/ui.module.css";
import type { Subject } from "@/lib/api";
import { useJob } from "@/lib/use-job";
import styles from "./quiz.module.css";

const SIZES = [5, 10, 15];

type Props = { subjects: Subject[]; topic: string; subjectId: number | null };

export default function NewQuiz({ subjects, topic, subjectId }: Props) {
  const router = useRouter();
  const job = useJob<{ quiz_id: string }>("quiz");
  const [error, setError] = useState("");
  const { forget, result } = job;

  useEffect(() => {
    if (!result) return;
    forget();
    router.push(`/quiz?id=${result.quiz_id}`);
  }, [forget, result, router]);

  function make(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const wanted = String(data.get("topic")).trim();
    if (!wanted) return setError("Enter a topic first.");
    setError("");
    job.start("/quizzes", {
      topic: wanted,
      count: Number(data.get("count")),
      subject_id: Number(data.get("subject")) || null,
    });
  }

  const known = subjects.some((subject) => subject.id === subjectId);
  return (
    <section className={ui.card} aria-label="Make a quiz">
      <h2>Make a quiz</h2>
      <form onSubmit={make} className={styles.form}>
        <label className={ui.field}>
          Topic
          <input name="topic" required maxLength={200} autoComplete="off" defaultValue={topic} />
        </label>
        <label className={ui.field}>
          Subject
          <select name="subject" defaultValue={known ? String(subjectId) : ""}>
            <option value="">All subjects</option>
            {subjects.map((subject) => (
              <option key={subject.id} value={subject.id}>
                {subject.name}
              </option>
            ))}
          </select>
        </label>
        <fieldset className={`${ui.chips} ${styles.sizes}`}>
          <legend>Number of questions</legend>
          {SIZES.map((size) => (
            <label key={size}>
              <input type="radio" name="count" value={size} defaultChecked={size === SIZES[0]} />
              {size}
            </label>
          ))}
        </fieldset>
        <div className={ui.row}>
          <button type="submit" disabled={job.working} className={ui.primary}>
            {job.working ? "Writing questions…" : "Make quiz"}
          </button>
        </div>
        <p role="status" className={ui.small}>
          {job.working &&
            (job.waiting
              ? "Waiting for the study server…"
              : "Writing your questions. This can take up to a minute or two.")}
        </p>
        <p role="alert" className={ui.problem}>
          {error || job.error}
        </p>
      </form>
    </section>
  );
}
