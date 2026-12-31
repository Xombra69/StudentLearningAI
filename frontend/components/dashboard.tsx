"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useSession } from "@/lib/session";
import styles from "./dashboard.module.css";

const FULL_DATE = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

function greeting(hour: number) {
  if (hour < 12) return "Good morning";
  return hour < 17 ? "Good afternoon" : "Good evening";
}

/** The main part, and boxes beside it. On small screens they are below. */
export function DashboardPage({ children, aside }: { children: ReactNode; aside: ReactNode }) {
  return (
    <div className={styles.page}>
      <div className={styles.main}>{children}</div>
      <div className={styles.aside}>{aside}</div>
    </div>
  );
}

/** Says hello. A fact without a value is still loading. */
export function Banner({ picture, facts }: { picture?: ReactNode; facts: [string, ReactNode][] }) {
  const { account } = useSession();
  const now = new Date();
  return (
    <section className={styles.banner} aria-label="About you">
      <div className={styles.hello}>
        <span aria-hidden="true" className={styles.picture}>
          {picture ?? account.name.trim().charAt(0).toUpperCase()}
        </span>
        <div>
          <h1>
            {greeting(now.getHours())}, {account.name}
          </h1>
          <p>{FULL_DATE.format(now).replace(",", "")}</p>
        </div>
      </div>
      <dl className={styles.facts}>
        {facts.map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value ?? "…"}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function Rings({ children }: { children: ReactNode }) {
  return <div className={styles.rings}>{children}</div>;
}

type RingProps = { href: string; name: string; value: ReactNode; part: number; note: string };

/** A box with a circle that fills up. `part` goes from 0 to 1. */
export function Ring({ href, name, value, part, note }: RingProps) {
  return (
    <Link href={href} className={styles.ring}>
      <span className={styles.circle}>
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <circle cx="50" cy="50" r="42" />
          {part > 0 && <circle cx="50" cy="50" r="42" pathLength="100" strokeDasharray={`${part * 100} 100`} />}
        </svg>
        <strong>{value}</strong>
      </span>
      <span className={styles.name}>{name}</span>
      <small>{note}</small>
    </Link>
  );
}
