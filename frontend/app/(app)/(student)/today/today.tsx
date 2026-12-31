"use client";

import Link from "next/link";
import admin from "@/components/admin.module.css";
import { Problem, Stats } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { MyCourse, Notifications } from "@/lib/api";
import { attendancePercent, dayAndTime, dayName, fromUtc, plural, timeOf } from "@/lib/dates";
import { useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import styles from "./today.module.css";

const UPDATES_SHOWN = 3;

type Task = { key: string; kind: "Quiz" | "Assignment"; title: string; course: string; due: string | null; href: string };

/** Class quizzes that are open and assignments before their deadline, the most urgent first. */
function tasksOf(courses: MyCourse[]): Task[] {
  const tasks = courses.flatMap((course): Task[] => [
    ...(course.quizzes ?? [])
      .filter((quiz) => quiz.state === "open" && !quiz.handed_in_at)
      .map((quiz) => ({
        key: `quiz${quiz.id}`,
        kind: "Quiz" as const,
        title: quiz.topic,
        course: course.name,
        due: quiz.closes_at,
        href: `/class-quiz?id=${quiz.id}`,
      })),
    ...course.assignments
      .filter((assignment) => !assignment.past && !assignment.handed_in)
      .map((assignment) => ({
        key: `assignment${assignment.id}`,
        kind: "Assignment" as const,
        title: assignment.title,
        course: course.name,
        due: assignment.due_at,
        href: `/marks#assignment-${assignment.id}`,
      })),
  ]);
  return tasks.sort((a, b) => (a.due ?? "9999").localeCompare(b.due ?? "9999"));
}

function dueText(due: string | null) {
  if (!due) return "No deadline";
  return dayName(due) === "Today" ? `Due today, ${timeOf(due)}` : `Due ${dayAndTime(due)}`;
}

function greeting(hour: number) {
  if (hour < 12) return "Good morning";
  return hour < 17 ? "Good afternoon" : "Good evening";
}

function Tasks({ tasks }: { tasks: Task[] }) {
  return (
    <section className={ui.card} aria-label="Tasks due">
      <h2>Tasks due</h2>
      {tasks.length === 0 && <p className={ui.small}>Nothing is due. New work from your faculty appears here.</p>}
      <ul className={admin.list}>
        {tasks.map((task) => (
          <li key={task.key} className={admin.line}>
            <span className={admin.who}>
              <Link href={task.href}>{task.title}</Link>
              <small>
                {task.kind} · {task.course}
              </small>
            </span>
            <span className={task.due && dayName(task.due) === "Today" ? `${ui.badge} ${ui.bad}` : ui.badge}>
              {dueText(task.due)}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Updates() {
  const { data, error } = useLoad<Notifications>("/notifications", 60);
  const items = data?.items.filter((item) => !item.read).slice(0, UPDATES_SHOWN) ?? [];
  return (
    <section className={ui.card} aria-label="Updates">
      <h2>Updates</h2>
      {items.length === 0 && (
        <p className={ui.small}>{data ? "Nothing new." : error || "Checking…"}</p>
      )}
      <ul className={admin.list}>
        {items.map((item) => (
          <li key={item.id} className={admin.who}>
            {item.title}
            <small>{item.body || fromUtc(item.created_at)}</small>
          </li>
        ))}
      </ul>
      <p className={styles.all}>
        <Link href="/notifications">See all notifications</Link>
      </p>
    </section>
  );
}

function Attendance({ courses }: { courses: MyCourse[] }) {
  const marked = courses.flatMap((course) => {
    const percent = course.attendance ? attendancePercent(course.attendance) : null;
    return percent === null ? [] : [{ ...course.attendance!, course, percent }];
  });
  return (
    <section className={ui.card} aria-label="Attendance">
      <h2>Attendance</h2>
      {marked.length === 0 ? (
        <p className={ui.small}>Your faculty have not marked any attendance yet.</p>
      ) : (
        <div className={styles.attendance}>
          <Stats
            items={marked.map(({ course, percent, attended, held }) => ({
              name: course.name,
              value: `${percent}%`,
              note: `${attended} of ${plural(held, "class", "classes")}`,
            }))}
          />
        </div>
      )}
    </section>
  );
}

/** The big links at the bottom, only for work that is waiting. */
function Available({ tasks }: { tasks: Task[] }) {
  const quizzes = tasks.filter((task) => task.kind === "Quiz");
  const assignments = tasks.filter((task) => task.kind === "Assignment");
  return (
    <div className={styles.tiles}>
      {quizzes.length > 0 && (
        <Link href="/quiz" className={`${styles.tile} ${styles.quiz}`}>
          <strong>New quiz available</strong>
          <span>{quizzes.length === 1 ? quizzes[0].title : `${quizzes.length} quizzes to take`}</span>
        </Link>
      )}
      {assignments.length > 0 && (
        <Link href={assignments[0].href} className={`${styles.tile} ${styles.assignment}`}>
          <strong>New assignment available</strong>
          <span>{assignments.length === 1 ? assignments[0].title : `${assignments.length} assignments to hand in`}</span>
        </Link>
      )}
    </div>
  );
}

export default function Today() {
  const { account } = useSession();
  const { data, error, reload } = useLoad<MyCourse[]>("/my-courses", 60);
  const tasks = data ? tasksOf(data) : [];
  return (
    <>
      <h1 className={ui.title}>
        {greeting(new Date().getHours())}, {account.name.split(" ")[0]}
      </h1>
      <p className={ui.lead}>
        {data && (tasks.length > 0 ? `You have ${plural(tasks.length, "task")} due.` : "You are all caught up.")}
      </p>
      {data ? (
        <Tasks tasks={tasks} />
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading your day…</p>
      )}
      <Updates />
      {data && <Attendance courses={data} />}
      {data && <Available tasks={tasks} />}
    </>
  );
}
