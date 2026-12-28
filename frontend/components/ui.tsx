import type { ReactNode } from "react";
import type { Task } from "@/lib/api";
import { plural } from "@/lib/dates";
import styles from "./ui.module.css";

export function Problem({ text, onRetry }: { text: string; onRetry?: () => void }) {
  return (
    <div className={styles.card}>
      <p role="alert">{text}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className={styles.button}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Stats({ items }: { items: { name: string; value: ReactNode; note?: string }[] }) {
  return (
    <dl className={styles.stats}>
      {items.map((item) => (
        <div key={item.name}>
          <dt>{item.name}</dt>
          <dd>{item.value}</dd>
          {item.note && <dd className={styles.note}>{item.note}</dd>}
        </div>
      ))}
    </dl>
  );
}

export function DueBadge({ due }: { due: Task["due"] }) {
  const text = {
    overdue: `Overdue by ${plural(-due.days, "day")}`,
    today: "Due today",
    soon: `Due in ${plural(due.days, "day")}`,
    later: `Due in ${plural(due.days, "day")}`,
  }[due.state];
  const urgent = due.state === "overdue" || due.state === "today";
  return <span className={`${styles.badge} ${urgent ? styles.bad : ""}`}>{text}</span>;
}

export function TodayBar({ today }: { today: { studied: number; limit: number; reached: boolean } }) {
  return (
    <div className={styles.today}>
      <label>
        Today: {today.studied} of {today.limit} minutes studied
        <progress value={Math.min(today.studied, today.limit)} max={today.limit} />
      </label>
      {today.reached && (
        <p>You have reached your daily limit. Take a break! You can still carry on if you want to.</p>
      )}
    </div>
  );
}
