"use client";

import { useState } from "react";
import { plural } from "@/lib/dates";
import styles from "./dashboard.module.css";

const MONTH = new Intl.DateTimeFormat("en-GB", { month: "long", year: "numeric" });
const FULL = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long" });
const WEEK = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

const keyOf = (day: Date) =>
  `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`;

type Props = {
  attendance: { day: string; attended: number; held: number }[];
  events: Map<string, string[]>; // deadlines and exams by day, as "2026-01-06"
};

/** One month with the student's attendance, deadlines and exams. */
export default function Calendar({ attendance, events }: Props) {
  const [first, setFirst] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const marked = new Map(attendance.map((day) => [day.day, day]));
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
          const classes = marked.get(key);
          const planned = events.get(key) ?? [];
          const about = [
            classes && `attended ${classes.attended} of ${plural(classes.held, "class", "classes")}`,
            ...planned,
          ].filter(Boolean);
          const look = [
            classes && (classes.attended < classes.held ? styles.absent : styles.present),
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
        <li><i className={styles.present} />Present</li>
        <li><i className={styles.absent} />Absent</li>
        <li><i className={styles.dot} />Due or exam</li>
      </ul>
    </section>
  );
}
