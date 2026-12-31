"use client";

import { useState } from "react";
import styles from "./dashboard.module.css";

const MONTH = new Intl.DateTimeFormat("en-GB", { month: "long", year: "numeric" });
const FULL = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long" });
const WEEK = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

const keyOf = (day: Date) =>
  `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`;

export type DayMark = { good: boolean; text: string };

type Props = {
  marks: Map<string, DayMark>; // coloured days, as "2026-01-06"
  events: Map<string, string[]>; // days with a dot, such as a deadline
  legend: { good?: string; bad?: string; event: string };
};

/** One month with attendance, deadlines and exams. */
export default function Calendar({ marks, events, legend }: Props) {
  const [first, setFirst] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const today = keyOf(new Date());
  const length = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
  const move = (months: number) => setFirst(new Date(first.getFullYear(), first.getMonth() + months, 1));

  return (
    <section className={styles.box} aria-label="Calendar">
      <div className={styles.month}>
        <h2 aria-live="polite">{MONTH.format(first)}</h2>
        <button type="button" aria-label="Month before" onClick={() => move(-1)}>
          ‹
        </button>
        <button type="button" aria-label="Next month" onClick={() => move(1)}>
          ›
        </button>
      </div>
      <ol className={styles.days}>
        {WEEK.map((name) => (
          <li key={name} aria-hidden="true" className={styles.weekday}>
            {name[0]}
          </li>
        ))}
        {Array.from({ length }, (_, index) => {
          const day = new Date(first.getFullYear(), first.getMonth(), index + 1);
          const key = keyOf(day);
          const mark = marks.get(key);
          const planned = events.get(key) ?? [];
          const about = [...(mark ? [mark.text] : []), ...planned];
          const look = [
            mark && (mark.good ? styles.present : styles.absent),
            planned.length > 0 && styles.planned,
            key === today && styles.now,
          ];
          return (
            <li
              key={key}
              className={look.filter(Boolean).join(" ")}
              style={index === 0 ? { gridColumnStart: day.getDay() + 1 } : undefined}
              title={about.join("\n") || undefined}
              aria-current={key === today ? "date" : undefined}
            >
              <span aria-hidden="true">{index + 1}</span>
              <span className={styles.hidden}>{[FULL.format(day), ...about].join(", ")}</span>
            </li>
          );
        })}
      </ol>
      <ul className={styles.legend} aria-label="Colours">
        {legend.good && <li><i className={styles.present} />{legend.good}</li>}
        {legend.bad && <li><i className={styles.absent} />{legend.bad}</li>}
        <li><i className={styles.dot} />{legend.event}</li>
      </ul>
    </section>
  );
}
