"use client";

import { useSearchParams } from "next/navigation";
import { useState, type SyntheticEvent } from "react";
import Back from "@/components/back";
import { Row, Rows } from "@/components/row";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { OfferedProgramme } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import styles from "./registration.module.css";

type Props = { course: OfferedProgramme; onChange: (all: OfferedProgramme[]) => void };

function OneCourse({ course, onChange }: Props) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });
  const canAdd = course.open && course.subjects.some((subject) => !subject.enrolled);

  async function register(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const subjects = new FormData(event.currentTarget).getAll("subject").map(Number);
    if (subjects.length === 0) return setMessage({ ok: false, text: "Choose at least one subject." });
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      onChange(await request<OfferedProgramme[]>(`/registration/${course.id}`, "POST", { subjects }));
      setMessage({ ok: true, text: "You are registered. Your subjects are in Notes now." });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return (
    <>
      <h1 className={ui.title}>{course.name}</h1>
      <p className={ui.lead}>
        {!course.registered
          ? "Choose your subjects, then register."
          : canAdd
            ? "You are registered. You can still add subjects."
            : "You are registered for this course."}
      </p>
      <form onSubmit={register} className={ui.card}>
        <fieldset className={styles.subjects} disabled={busy}>
          <legend>Subjects</legend>
          {course.subjects.map((subject) => (
            // Also remade when it is enrolled, so that it shows the new state
            <label key={`${subject.id}/${subject.enrolled}`}>
              <input
                type="checkbox"
                name="subject"
                value={subject.id}
                defaultChecked={subject.enrolled || !course.registered}
                disabled={subject.enrolled || !course.open}
              />
              <span>
                <strong>{subject.name}</strong>
                <small>{[subject.code, subject.term].filter(Boolean).join(" · ")}</small>
              </span>
              {subject.enrolled && <span className={`${ui.badge} ${ui.good}`}>Enrolled</span>}
            </label>
          ))}
        </fieldset>
        {canAdd && (
          <button type="submit" disabled={busy} className={ui.primary}>
            {busy ? "Registering…" : course.registered ? "Add these subjects" : "Register"}
          </button>
        )}
        <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
          {message.text}
        </p>
        <p className={ui.small}>Need to drop a subject? Ask your administrator.</p>
      </form>
    </>
  );
}

export default function Registration() {
  const id = Number(useSearchParams().get("id"));
  const { data, error, reload, update } = useLoad<OfferedProgramme[]>("/registration");
  const course = data?.find((c) => c.id === id);

  return (
    <>
      {id > 0 && <Back href="/registration">All courses</Back>}
      {course ? (
        <OneCourse key={id} course={course} onChange={(changed) => update(() => changed)} />
      ) : (
        <>
          <h1 className={ui.title}>Course registration</h1>
          <p className={ui.lead}>Click a course to choose its subjects and register for it.</p>
          {!data ? (
            error ? (
              <Problem text={error} onRetry={reload} />
            ) : (
              <p role="status">Loading the courses…</p>
            )
          ) : id > 0 ? (
            <p role="status">This course is not open for registration.</p>
          ) : data.length === 0 ? (
            <p className={ui.card}>No course is open for registration now. Your college opens them.</p>
          ) : (
            <Rows label="Courses">
              {data.map((c) => (
                <Row
                  key={c.id}
                  href={`/registration?id=${c.id}`}
                  name={c.name}
                  about={plural(c.subjects.length, "subject")}
                >
                  <span className={c.registered ? `${ui.badge} ${ui.good}` : ui.badge}>
                    {c.registered ? "Registered" : "Open for registration"}
                  </span>
                </Row>
              ))}
            </Rows>
          )}
        </>
      )}
    </>
  );
}
