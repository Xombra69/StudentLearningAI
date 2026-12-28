"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Problem, Stats } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Advice, Progress as ProgressInfo, Subject } from "@/lib/api";
import { fromUtc } from "@/lib/dates";
import { notesLink, quizLink } from "@/lib/links";
import { useLoad } from "@/lib/use-load";
import Plan from "./plan";
import styles from "./progress.module.css";

const COLOURS = { Weak: ui.bad, Developing: "", Strong: ui.good };

/** Loaded apart from the numbers, because finding the closest material can take a moment. */
function NextStep({ subjectId }: { subjectId: number | null }) {
  const { data, error } = useLoad<Advice>(
    subjectId ? `/progress/advice?subject_id=${subjectId}` : "/progress/advice",
  );
  return (
    <section className={ui.card} aria-label="What to do next">
      <h2>What to do next</h2>
      {data ? (
        <>
          <p>
            <strong>
              {data.action}
              {data.topic && `: ${data.topic}`}
            </strong>
          </p>
          <p>{data.reason}</p>
          {data.source && <p className={ui.small}>Closest study material: {data.source}</p>}
          <p className={styles.links}>
            {data.topic && (
              <Link href={notesLink(data.topic, subjectId)}>Write notes on this topic</Link>
            )}
            <Link href={quizLink(data.topic, subjectId)}>
              {data.topic ? "Take a quiz on this topic" : "Take a quiz"}
            </Link>
            {data.action === "Explanation" && <Link href="/chat">Open Chat</Link>}
          </p>
        </>
      ) : (
        <p role="status" className={ui.small}>
          {error || "Choosing your next step…"}
        </p>
      )}
    </section>
  );
}

function Topics({ topics }: { topics: ProgressInfo["topics"] }) {
  return (
    <section className={ui.card} aria-label="Topics">
      <h2>Topics</h2>
      <p className={ui.small}>Weakest first. Below 60% is weak, 75% and above is strong.</p>
      <ul className={styles.list}>
        {topics.map((topic) => (
          <li key={topic.topic}>
            <div className={styles.head}>
              <strong>{topic.topic}</strong>
              <span className={`${ui.badge} ${COLOURS[topic.level]}`}>{topic.level}</span>
            </div>
            <label className={styles.bar}>
              {topic.percent}%, {topic.correct} of {topic.total} correct
              <progress value={topic.percent} max={100} />
            </label>
            <details>
              <summary>Quiz scores ({topic.attempts.length})</summary>
              <ul>
                {topic.attempts.map((attempt, index) => (
                  <li key={index}>
                    {fromUtc(attempt.taken_at)}: {attempt.score} / {attempt.total} (
                    {Math.round((100 * attempt.score) / attempt.total)}%)
                  </li>
                ))}
              </ul>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Results({ subjectId }: { subjectId: number | null }) {
  const { data, error, reload } = useLoad<ProgressInfo>(
    subjectId ? `/progress?subject_id=${subjectId}` : "/progress",
  );
  if (!data) {
    if (error) return <Problem text={error} onRetry={reload} />;
    return <p role="status">Loading your progress…</p>;
  }
  return (
    <>
      <Stats
        items={[
          { name: "Average score", value: data.average === null ? "–" : `${data.average}%` },
          { name: "Topics tested", value: data.topics.length },
          { name: "Questions asked in chat", value: data.questions_asked ?? "–" },
        ]}
      />
      {data.topics.length > 0 ? (
        <>
          <NextStep subjectId={subjectId} />
          <Topics topics={data.topics} />
        </>
      ) : (
        <p className={ui.card}>
          <Link href="/quiz">Take a quiz</Link> to see your progress in each topic.
        </p>
      )}
      {(data.recurring.length > 0 || data.revise.length > 0) && (
        <section className={ui.card} aria-label="Revise these">
          <h2>Revise these</h2>
          {data.recurring.length > 0 && (
            <p>You made mistakes in more than one quiz on: {data.recurring.join(", ")}.</p>
          )}
          {data.revise.length > 0 && (
            <ul className={styles.revise}>
              {data.revise.map((question, index) => (
                <li key={index}>{question}</li>
              ))}
            </ul>
          )}
        </section>
      )}
      {data.plan.length > 0 && <Plan progress={data} />}
    </>
  );
}

export default function Progress() {
  const router = useRouter();
  const wanted = Number(useSearchParams().get("subject"));
  const { data, error, reload } = useLoad<Subject[]>("/subjects");
  const subjectId = data?.find((subject) => subject.id === wanted)?.id ?? null;

  return (
    <>
      <h1 className={ui.title}>My progress</h1>
      <p className={ui.lead}>How you are doing in each topic and in your study plan.</p>
      {data ? (
        <>
          {data.length > 0 && (
            <label className={`${ui.field} ${styles.choose}`}>
              Subject
              <select
                value={subjectId ?? ""}
                onChange={(event) =>
                  router.replace(
                    event.target.value ? `/progress?subject=${event.target.value}` : "/progress",
                    { scroll: false },
                  )
                }
              >
                <option value="">All subjects</option>
                {data.map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          <Results key={subjectId} subjectId={subjectId} />
        </>
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading your progress…</p>
      )}
    </>
  );
}
