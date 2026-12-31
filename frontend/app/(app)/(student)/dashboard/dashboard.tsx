"use client";

import Link from "next/link";
import Calendar, { type DayMark } from "@/components/calendar";
import { Banner, DashboardPage, Ring, Rings } from "@/components/dashboard";
import styles from "@/components/dashboard.module.css";
import Picture from "@/components/picture";
import { Row, Rows } from "@/components/row";
import { Problem, Stats } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { DashboardNumbers, MyCourse, Notifications, Profile } from "@/lib/api";
import { attendancePercent, dayAndTime, dayName, plural, timeOf } from "@/lib/dates";
import { useLoad, useNewPicture } from "@/lib/use-load";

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
      .filter((assignment) => !assignment.past && !assignment.handed_in && !assignment.handed_in_at)
      .map((assignment) => ({
        key: `assignment${assignment.id}`,
        kind: "Assignment" as const,
        title: assignment.title,
        course: course.name,
        due: assignment.due_at,
        href: `/my-assignments?id=${assignment.id}`,
      })),
  ]);
  return tasks.sort((a, b) => (a.due ?? "9999").localeCompare(b.due ?? "9999"));
}

/** Deadlines and exams for the calendar, also those that have passed. */
function eventsOf(courses: MyCourse[]) {
  const events = new Map<string, string[]>();
  const add = (moment: string | null, text: string) => {
    if (!moment) return;
    const day = moment.slice(0, 10);
    events.set(day, [...(events.get(day) ?? []), text]);
  };
  for (const course of courses) {
    for (const exam of course.exams) add(exam.exam_date, `Exam: ${exam.name}, ${course.name}`);
    for (const assignment of course.assignments) add(assignment.due_at, `Assignment due: ${assignment.title}`);
    for (const quiz of course.quizzes ?? []) add(quiz.closes_at, `Quiz closes: ${quiz.topic}`);
  }
  return events;
}

function dueText(due: string | null) {
  if (!due) return "No deadline";
  return dayName(due) === "Today" ? `Due today, ${timeOf(due)}` : `Due ${dayAndTime(due)}`;
}

function Circles({ courses, tasks }: { courses: MyCourse[]; tasks: Task[] }) {
  const { data: news } = useLoad<Notifications>("/notifications", 60);
  const assignments = courses.flatMap((course) => course.assignments);
  const quizzes = courses.flatMap((course) => course.quizzes ?? []);
  const handedIn = assignments.filter((one) => one.handed_in || one.handed_in_at).length;
  const taken = quizzes.filter((one) => one.handed_in_at).length;
  const waiting = (kind: Task["kind"]) => {
    const count = tasks.filter((task) => task.kind === kind).length;
    return count > 0 ? `${count} waiting` : "None waiting";
  };
  const held = courses.reduce((sum, course) => sum + (course.attendance?.held ?? 0), 0);
  const attended = courses.reduce((sum, course) => sum + (course.attendance?.attended ?? 0), 0);
  const percent = attendancePercent({ attended, held });
  return (
    <Rings>
      <Ring
        href="/notifications"
        name="Notifications"
        value={news ? news.unread : "…"}
        part={news?.unread ? 1 : 0}
        note="Not read yet"
      />
      <Ring
        href="/my-assignments"
        name="Assignments"
        value={`${handedIn}/${assignments.length}`}
        part={assignments.length ? handedIn / assignments.length : 0}
        note={waiting("Assignment")}
      />
      <Ring
        href="/quiz"
        name="Quizzes"
        value={`${taken}/${quizzes.length}`}
        part={quizzes.length ? taken / quizzes.length : 0}
        note={waiting("Quiz")}
      />
      <Ring
        href="#attendance"
        name="Attendance"
        value={percent === null ? "–" : `${percent}%`}
        part={(percent ?? 0) / 100}
        note={held === 0 ? "Not marked yet" : "All subjects"}
      />
    </Rings>
  );
}

function Tasks({ tasks }: { tasks: Task[] }) {
  return (
    <section className={ui.card} aria-label="Tasks due">
      <h2>Tasks due</h2>
      {tasks.length === 0 && <p className={ui.small}>Nothing is due. New work from your faculty appears here.</p>}
      <Rows>
        {tasks.map((task) => (
          <Row key={task.key} href={task.href} name={task.title} about={`${task.kind} · ${task.course}`}>
            <span className={task.due && dayName(task.due) === "Today" ? `${ui.badge} ${ui.bad}` : ui.badge}>
              {dueText(task.due)}
            </span>
          </Row>
        ))}
      </Rows>
    </section>
  );
}

function Attendance({ courses }: { courses: MyCourse[] }) {
  const marked = courses.flatMap((course) => {
    const percent = course.attendance ? attendancePercent(course.attendance) : null;
    return percent === null ? [] : [{ ...course.attendance!, course, percent }];
  });
  return (
    <section id="attendance" className={ui.card} aria-label="Attendance">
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

function Score({ average, quizzes }: DashboardNumbers) {
  return (
    <Link href="/progress" className={styles.box}>
      <h2>Your score</h2>
      <p className={styles.big}>{average === null ? "–" : `${average}%`}</p>
      <progress max={100} value={average ?? 0} aria-label="Average quiz score" />
      <p className={ui.small}>
        {quizzes === 0 ? "Take a quiz to see your average." : `Average of ${plural(quizzes, "quiz", "quizzes")}`}
      </p>
    </Link>
  );
}

function Streak({ streak, best_streak }: DashboardNumbers) {
  return (
    <section className={styles.box} aria-label="Learning streak">
      <h2>Learning streak</h2>
      <p className={ui.small}>Days in a row with a quiz or a hand&#8209;in</p>
      <dl className={styles.streak}>
        <div>
          <dt>Now</dt>
          <dd>
            <span aria-hidden="true">🔥 </span>
            {streak}
          </dd>
        </div>
        <div>
          <dt>My best</dt>
          <dd>
            <span aria-hidden="true">🏆 </span>
            {best_streak}
          </dd>
        </div>
      </dl>
    </section>
  );
}

export default function Dashboard() {
  const { data: courses, error, reload } = useLoad<MyCourse[]>("/my-courses", 60);
  const { data: numbers } = useLoad<DashboardNumbers>("/dashboard", 60);
  const { data: me, reload: reloadMe } = useLoad<Profile>("/me", 60);
  useNewPicture(reloadMe);
  const tasks = courses ? tasksOf(courses) : [];
  const marks = new Map<string, DayMark>(
    numbers?.attendance.map(({ day, attended, held }) => [
      day,
      { good: attended === held, text: `Attended ${attended} of ${plural(held, "class", "classes")}` },
    ]),
  );
  return (
    <DashboardPage
      aside={
        <>
          {numbers && <Score {...numbers} />}
          {numbers && <Streak {...numbers} />}
          <Calendar
            marks={marks}
            events={eventsOf(courses ?? [])}
            legend={{ good: "Present", bad: "Absent", event: "Due or exam" }}
          />
        </>
      }
    >
      <Banner
        picture={me ? <Picture avatar={me.avatar} photo={me.photo} /> : undefined}
        facts={[
          ["Roll number", numbers && (numbers.roll_number || "Not set")],
          ["Course", me && (me.course || "Not set")],
          ["Year", numbers && (numbers.year ?? "Not set")],
          ["Subjects", courses?.length],
        ]}
      />
      {courses ? (
        <>
          <Circles courses={courses} tasks={tasks} />
          <Tasks tasks={tasks} />
          <Attendance courses={courses} />
        </>
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading your dashboard…</p>
      )}
    </DashboardPage>
  );
}
