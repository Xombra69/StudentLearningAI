"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Problem, TodayBar } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { StudySession, Subject, Today } from "@/lib/api";
import { dayAndTime } from "@/lib/dates";
import { quizLink } from "@/lib/links";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import styles from "./study.module.css";
import TopicNotes from "./topic-notes";

export default function Study() {
  const { request } = useSession();
  const router = useRouter();
  const wanted = Number(useSearchParams().get("session"));
  const sessions = useLoad<StudySession[]>("/sessions?state=planned");
  const subjects = useLoad<Subject[]>("/subjects");
  const today = useLoad<Today>("/today");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  const list = sessions.data;
  const session = list?.find((s) => s.id === wanted) ?? list?.[0];
  const subject = subjects.data?.find((s) => s.id === session?.subject_id)?.name;

  function choose(id: number) {
    setError("");
    setDone("");
    router.replace(`/study?session=${id}`, { scroll: false });
  }

  async function finish() {
    if (!session) return;
    setBusy(true);
    setError("");
    setDone("");
    try {
      await request(`/sessions/${session.id}/done`, "POST");
      setDone(`Well done! "${session.topic ?? session.title}" is marked as done.`);
      sessions.update((old) => old.filter((s) => s.id !== session.id));
      today.reload();
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  return (
    <>
      <h1 className={ui.title}>Study session</h1>
      <p className={ui.lead}>Work on a session you planned, and mark it done when you finish.</p>
      {today.data && <TodayBar today={today.data} />}
      <p role="status" className={ui.success}>
        {done}
      </p>

      {!list ? (
        sessions.error ? (
          <Problem text={sessions.error} onRetry={sessions.reload} />
        ) : (
          <p role="status">Loading your sessions…</p>
        )
      ) : !session ? (
        <p className={ui.card}>
          No upcoming sessions. Add a task and build your schedule on the{" "}
          <Link href="/planner">Planner</Link>.
        </p>
      ) : (
        <>
          <label className={`${ui.field} ${styles.choose}`}>
            Session
            <select value={session.id} onChange={(event) => choose(Number(event.target.value))}>
              {list.map((s) => (
                <option key={s.id} value={s.id}>
                  {dayAndTime(s.start_time)}: {s.topic ?? s.title}
                </option>
              ))}
            </select>
          </label>
          <section className={ui.card} aria-label="This session">
            <h2>{session.topic ?? session.title}</h2>
            <p className={ui.small}>
              {subject && `${subject}. `}
              {session.topic && `${session.title}. `}
              {dayAndTime(session.start_time)}, {session.minutes} minutes
            </p>
            <button type="button" disabled={busy} onClick={finish} className={`${ui.primary} ${styles.done}`}>
              {busy ? "Saving…" : "Mark done"}
            </button>
            <p role="alert" className={ui.problem}>
              {error}
            </p>
            <p className={ui.more}>
              <Link href={quizLink(session.study_topic, session.subject_id)}>
                Take a quiz on this topic
              </Link>
            </p>
          </section>
          <TopicNotes
            key={session.study_topic}
            topic={session.study_topic}
            subjectId={session.subject_id}
          />
        </>
      )}
    </>
  );
}
