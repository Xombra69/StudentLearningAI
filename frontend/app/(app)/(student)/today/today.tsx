"use client";

import Link from "next/link";
import { useState } from "react";
import Markdown from "@/components/markdown";
import { Problem, Stats } from "@/components/ui";
import { quizLink } from "@/lib/links";
import ui from "@/components/ui.module.css";
import type { NextActivity, Today as TodayInfo } from "@/lib/api";
import { useSession } from "@/lib/session";
import { useJob } from "@/lib/use-job";
import { useLoad } from "@/lib/use-load";
import styles from "./today.module.css";

const TIMES = [5, 15, 30, 45, 60, 90, 120];

function greeting(hour: number) {
  if (hour < 12) return "Good morning";
  return hour < 17 ? "Good afternoon" : "Good evening";
}

function Activity({ activity }: { activity: NextActivity }) {
  return (
    <section className={ui.card} aria-label="Your next activity">
      {activity.break_notice && <p className={styles.notice}>{activity.break_notice}</p>}
      <h2>
        {activity.action}
        {activity.topic && `: ${activity.topic}`}
      </h2>
      {activity.subject && <p className={ui.small}>Subject: {activity.subject}</p>}
      <div className={`${ui.text} ${styles.result}`}>
        <p>{activity.reason}</p>
        {activity.mistakes.length > 0 && (
          <ul>
            {activity.mistakes.map((mistake) => (
              <li key={mistake.question}>
                {mistake.question} <strong>Answer: {mistake.correct_answer}</strong>
              </li>
            ))}
          </ul>
        )}
        {activity.answer && <Markdown text={activity.answer} />}
        {activity.quiz_id ? (
          <p>
            <Link href={`/quiz?id=${activity.quiz_id}`}>Take the quiz made for you</Link>
          </p>
        ) : (
          !activity.answer &&
          activity.mistakes.length === 0 && (
            <p>
              <Link href={quizLink(activity.topic)}>
                {activity.topic ? `Take a quiz on ${activity.topic}` : "Take a quiz"}
              </Link>
            </p>
          )
        )}
      </div>
      <details className={ui.more}>
        <summary>How the agents decided</summary>
        <ul>
          {activity.log.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </details>
    </section>
  );
}

export default function Today() {
  const { account } = useSession();
  const today = useLoad<TodayInfo>("/today", 60);
  const next = useJob<NextActivity>("next-activity");
  const [minutes, setMinutes] = useState(30);
  const info = today.data;

  return (
    <>
      <h1 className={ui.title}>
        {greeting(new Date().getHours())}, {account.name.split(" ")[0]}
      </h1>
      <p className={ui.lead}>
        Say how much time you have, and the agents will pick your best next step.
      </p>

      {info ? (
        <Stats
          items={[
            {
              name: "Studied today",
              value: `${info.studied} min`,
              note: `Daily limit: ${info.limit} min`,
            },
            { name: "Tasks due soon", value: info.due_soon, note: "In the next 2 days" },
            { name: "Quizzes taken", value: info.quizzes },
            { name: "Average score", value: info.average === null ? "–" : `${info.average}%` },
          ]}
        />
      ) : today.error ? (
        <Problem text={today.error} onRetry={today.reload} />
      ) : (
        <p role="status">Loading your numbers…</p>
      )}

      {info && info.reminders.length > 0 && (
        <section className={ui.card}>
          <h2>Reminders</h2>
          <ul className={styles.reminders}>
            {info.reminders.map((reminder) => (
              <li key={reminder}>{reminder}</li>
            ))}
          </ul>
        </section>
      )}

      <section className={ui.card}>
        <h2>What should I do now?</h2>
        <fieldset className={ui.chips} disabled={next.working}>
          <legend>Time I have now</legend>
          {TIMES.map((time) => (
            <label key={time}>
              <input
                type="radio"
                name="minutes"
                checked={minutes === time}
                onChange={() => setMinutes(time)}
              />
              {time} min
            </label>
          ))}
        </fieldset>
        <button
          type="button"
          className={ui.primary}
          disabled={next.working}
          onClick={() => next.start("/next-activity", { minutes })}
        >
          {next.working ? "Working…" : "Plan my next activity"}
        </button>
        <p role="status" className={ui.small}>
          {next.working &&
            (next.waiting
              ? "Waiting for the study server…"
              : "The agents are working. This usually takes a few seconds.")}
        </p>
        <p role="alert" className={ui.problem}>
          {next.error}
        </p>
      </section>

      {next.result && <Activity activity={next.result} />}
    </>
  );
}
