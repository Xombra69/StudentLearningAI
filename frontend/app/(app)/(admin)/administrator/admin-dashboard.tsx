"use client";

import Calendar from "@/components/calendar";
import { Banner, DashboardPage, Ring, Rings } from "@/components/dashboard";
import { Row, Rows } from "@/components/row";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { AdminNumbers } from "@/lib/api";
import { fromUtc, plural } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";

const NO_MARKS = new Map();

type Missing = AdminNumbers["missing"][number];

const MISSING: Record<Missing["kind"], { page: string; one: string; text: (count: number) => string }> = {
  sign_in: { page: "/people", one: "id", text: (n) => `${plural(n, "person", "people")} cannot sign in yet` },
  faculty: { page: "/courses", one: "subject", text: (n) => `${plural(n, "subject")} without faculty` },
  students: { page: "/courses", one: "subject", text: (n) => `${plural(n, "subject")} without students` },
  record: { page: "/people", one: "id", text: (n) => `${plural(n, "student")} without a roll number or year` },
  department: { page: "/people", one: "id", text: (n) => `${n} faculty without a department` },
};

/** Things to complete. If it is about one person or subject, a click opens that one. */
function ToDo({ missing }: Pick<AdminNumbers, "missing">) {
  return (
    <section className={ui.card} aria-label="To complete">
      <h2>To complete</h2>
      {missing.length === 0 && <p className={ui.small}>Nothing is missing.</p>}
      <Rows>
        {missing.map(({ kind, count, first }) => {
          const { page, one, text } = MISSING[kind];
          const names = first.map((item) => item.name).join(", ");
          return (
            <Row
              key={kind}
              href={count === 1 ? `${page}?${one}=${first[0].id}` : page}
              name={text(count)}
              about={count > first.length ? `${names} and ${count - first.length} more` : names}
            />
          );
        })}
      </Rows>
    </section>
  );
}

function Changes({ changes }: Pick<AdminNumbers, "changes">) {
  return (
    <section className={ui.card} aria-label="Latest changes">
      <h2>Latest changes</h2>
      {changes.length === 0 && <p className={ui.small}>Changes to marks, exams and accounts appear here.</p>}
      <Rows>
        {changes.map((entry) => (
          <Row
            key={entry.id}
            href="/activity"
            name={entry.about}
            about={[entry.changes[0], entry.actor, fromUtc(entry.created_at)].filter(Boolean).join(" · ")}
          />
        ))}
      </Rows>
    </section>
  );
}

export default function AdminDashboard() {
  const { data, error, reload } = useLoad<AdminNumbers>("/admin/dashboard");
  const events = new Map<string, string[]>();
  for (const { day, title } of data?.exams ?? []) events.set(day, [...(events.get(day) ?? []), title]);

  return (
    <DashboardPage aside={<Calendar marks={NO_MARKS} events={events} legend={{ event: "Exam" }} />}>
      <Banner
        facts={[
          ["Students", data?.students],
          ["Faculty", data?.faculty],
          ["Courses", data?.programmes],
          ["Subjects", data?.subjects],
        ]}
      />
      {data ? (
        <>
          <Rings>
            <Ring
              href="/people"
              name="Accounts"
              value={`${data.can_sign_in}/${data.people}`}
              part={data.people ? data.can_sign_in / data.people : 0}
              note="Can sign in"
            />
            <Ring
              href="/courses"
              name="Subjects"
              value={`${data.with_faculty}/${data.subjects}`}
              part={data.subjects ? data.with_faculty / data.subjects : 0}
              note="Have faculty"
            />
            <Ring
              href="/overview"
              name="Exam average"
              value={data.exam_average === null ? "–" : `${data.exam_average}%`}
              part={(data.exam_average ?? 0) / 100}
              note={data.exam_average === null ? "Too few results" : "All subjects"}
            />
            <Ring
              href="/overview"
              name="Need support"
              value={data.support ?? "–"}
              part={data.support && data.students ? data.support / data.students : 0}
              note={data.support === null ? "Too few results" : "On a support list"}
            />
          </Rings>
          <ToDo missing={data.missing} />
          <Changes changes={data.changes} />
        </>
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading your dashboard…</p>
      )}
    </DashboardPage>
  );
}
