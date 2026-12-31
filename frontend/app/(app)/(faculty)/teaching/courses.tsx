"use client";

import type { ReactNode } from "react";
import Back from "@/components/back";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { CourseName, TaughtCourse } from "@/lib/api";
import { plural } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";

type Tools = { reload: () => void; update: (course: TaughtCourse) => void };
type Inside = (course: TaughtCourse, tools: Tools) => ReactNode;

function CourseCard({ name, children }: { name: CourseName; children: Inside }) {
  const { data, error, reload, update } = useLoad<TaughtCourse>(`/teaching/courses/${name.id}`);
  return (
    <section className={ui.card} aria-label={`${name.code} ${name.name}`}>
      <h2>
        {name.code} · {name.name}
      </h2>
      {data ? (
        <>
          <p className={ui.small}>
            {[data.term, plural(data.students, "student")].filter(Boolean).join(" · ")}
          </p>
          {children(data, { reload, update: (changed) => update(() => changed) })}
        </>
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading the subject…</p>
      )}
    </section>
  );
}

type OneProps = { id: number; back: string; backTo: string; children: Inside };

/** A page about one thing of a course, such as an exam. */
export function OneCourse({ id, back, backTo, children }: OneProps) {
  const { data, error, reload, update } = useLoad<TaughtCourse>(`/teaching/courses/${id}`);
  return (
    <>
      <Back href={back}>{backTo}</Back>
      {data ? (
        children(data, { reload, update: (changed) => update(() => changed) })
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading…</p>
      )}
    </>
  );
}

/** A page with one part for each course the person teaches. */
export default function Courses({ title, lead, children }: { title: string; lead: string; children: Inside }) {
  const { data, error, reload } = useLoad<CourseName[]>("/teaching/courses");
  return (
    <>
      <h1 className={ui.title}>{title}</h1>
      <p className={ui.lead}>{lead}</p>
      {data === null ? (
        error ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">Loading your subjects…</p>
        )
      ) : data.length === 0 ? (
        <p className={ui.card}>
          You have no subjects yet. An administrator can add you to the subjects you teach.
        </p>
      ) : (
        data.map((course) => (
          <CourseCard key={course.id} name={course}>
            {children}
          </CourseCard>
        ))
      )}
    </>
  );
}
