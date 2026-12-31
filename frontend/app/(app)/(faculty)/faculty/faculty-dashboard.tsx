"use client";

import Calendar, { type DayMark } from "@/components/calendar";
import { Banner, DashboardPage, Ring, Rings } from "@/components/dashboard";
import { Row, Rows } from "@/components/row";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { FacultyNumbers } from "@/lib/api";
import { today } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";

const share = (part: number, whole: number) => (whole > 0 ? part / whole : 0);

const TASKS: Record<FacultyNumbers["tasks"][number]["kind"], (task: FacultyNumbers["tasks"][number]) => [string, string]> = {
  grade: (task) => [`/assignments?course=${task.course_id}&id=${task.id}`, `${task.count} to grade`],
  publish_assignment: (task) => [`/assignments?course=${task.course_id}&id=${task.id}`, "Results to publish"],
  publish_exam: (task) => [`/exams?course=${task.course_id}&id=${task.id}`, "Marks to publish"],
  draft_quiz: (task) => [`/class-quizzes?id=${task.id}`, "Quiz to publish"],
  release_quiz: (task) => [`/class-quizzes?id=${task.id}`, "Results to release"],
};

function Tasks({ tasks }: Pick<FacultyNumbers, "tasks">) {
  return (
    <section className={ui.card} aria-label="Waiting for you">
      <h2>Waiting for you</h2>
      {tasks.length === 0 && <p className={ui.small}>Nothing is waiting. New work from your students appears here.</p>}
      <Rows>
        {tasks.map((task) => {
          const [href, text] = TASKS[task.kind](task);
          return (
            <Row key={task.kind + task.id} href={href} name={task.title} about={task.course}>
              <span className={ui.badge}>{text}</span>
            </Row>
          );
        })}
      </Rows>
    </section>
  );
}

export default function FacultyDashboard() {
  const { data, error, reload } = useLoad<FacultyNumbers>("/teaching/dashboard", 60);

  const marks = new Map<string, DayMark>();
  for (const { day, courses } of data?.attendance ?? []) {
    marks.set(day, { good: true, text: `Attendance marked: ${courses.join(", ")}` });
  }
  const events = new Map<string, string[]>();
  for (const { day, title } of data?.events ?? []) events.set(day, [...(events.get(day) ?? []), title]);
  const marked = data?.attendance.find(({ day }) => day === today())?.courses.length ?? 0;

  return (
    <DashboardPage
      aside={<Calendar marks={marks} events={events} legend={{ good: "Attendance marked", event: "Due or exam" }} />}
    >
      <Banner
        facts={[
          ["Department", data && (data.department || "Not set")],
          ["Subjects", data?.subjects],
          ["Students", data?.students],
        ]}
      />
      {data ? (
        <>
          <Rings>
            <Ring
              href="/assignments"
              name="Assignments"
              value={`${data.graded}/${data.handed_in}`}
              part={share(data.graded, data.handed_in)}
              note={data.handed_in > data.graded ? `${data.handed_in - data.graded} to grade` : "All graded"}
            />
            <Ring
              href="/class-quizzes"
              name="Class quizzes"
              value={data.open_quizzes}
              part={share(data.open_quizzes, data.quizzes)}
              note={`Open now, of ${data.quizzes}`}
            />
            <Ring
              href="/attendance"
              name="Attendance"
              value={`${marked}/${data.subjects}`}
              part={share(marked, data.subjects)}
              note="Marked today"
            />
            <Ring
              href="/support"
              name="Student support"
              value={data.support}
              part={share(data.support, data.students)}
              note="May need support"
            />
          </Rings>
          <Tasks tasks={data.tasks} />
        </>
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading your dashboard…</p>
      )}
    </DashboardPage>
  );
}
