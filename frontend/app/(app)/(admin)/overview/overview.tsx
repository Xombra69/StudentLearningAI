"use client";

import admin from "@/components/admin.module.css";
import { Problem, Stats } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { GroupTotals, Overview as Info } from "@/lib/api";
import { useLoad } from "@/lib/use-load";

const NONE = "–";
const percent = (value: number | null) => (value === null ? NONE : `${value}%`);

type Row = GroupTotals & { key: string | number; name: string; cells: (string | number)[] };

function Totals({ label, columns, rows }: { label: string; columns: string[]; rows: Row[] }) {
  return (
    // A wide table scrolls inside its box, also with the keyboard
    <div className={`${admin.scroll} ${admin.totals}`} role="region" aria-label={label} tabIndex={0}>
      <table>
        <thead>
          <tr>
            {[...columns, "Students", "Exams", "Assignments", "Class quizzes", "Need support"].map(
              (name) => (
                <th key={name} scope="col">
                  {name}
                </th>
              ),
            )}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key}>
              <th scope="row">{row.name}</th>
              {row.cells.map((cell, at) => (
                <td key={at}>{cell}</td>
              ))}
              <td>{percent(row.exams)}</td>
              <td>{percent(row.assignments)}</td>
              <td>{percent(row.quizzes)}</td>
              <td>{row.support ?? NONE}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Study({ study, smallest }: { study: Info["study"]; smallest: number }) {
  return (
    <section className={ui.card} aria-label="Private study in the last 7 days">
      <h2>Private study in the last 7 days</h2>
      {study ? (
        <div className={admin.space}>
          <Stats
            items={[
              { name: "Students who studied", value: study.students },
              { name: "Hours of finished sessions", value: Math.round(study.minutes / 6) / 10 },
              { name: "Practice quizzes", value: study.quizzes },
            ]}
          />
        </div>
      ) : (
        <p>Fewer than {smallest} students studied, so nothing is shown.</p>
      )}
    </section>
  );
}

export default function Overview() {
  const { data, error, reload } = useLoad<Info>("/admin/overview");

  return (
    <>
      <h1 className={ui.title}>Overview</h1>
      <p className={ui.lead}>
        Average results by department and course, with everything faculty have recorded so far.
      </p>
      {data === null ? (
        error ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">Loading the totals…</p>
        )
      ) : (
        <>
          <Stats
            items={[
              { name: "Students", value: data.students },
              { name: "Faculty", value: data.faculty },
              { name: "Courses", value: data.courses.length },
              { name: "Exam average", value: percent(data.totals.exams) },
              { name: "Need support", value: data.totals.support ?? NONE },
            ]}
          />
          {data.courses.length === 0 ? (
            <p className={ui.card}>There are no courses yet. Add them on the Courses page.</p>
          ) : (
            <>
              <section className={ui.card} aria-label="How to read this">
                <p className={ui.small}>
                  {NONE} means that fewer than {data.smallest_group} students have results. Such
                  courses are also left out of the department and institution numbers, so that
                  no total shows one person&apos;s result. “Need support” counts students on the
                  support list that faculty see.
                </p>
              </section>
              <section className={ui.card} aria-label="Departments">
                <h2>Departments</h2>
                <p className={ui.small}>A course belongs to the departments of its faculty.</p>
                <Totals
                  label="Totals by department"
                  columns={["Department", "Courses"]}
                  rows={data.departments.map((d) => ({ ...d, key: d.name, cells: [d.courses, d.students] }))}
                />
              </section>
              <section className={ui.card} aria-label="Courses">
                <h2>Courses</h2>
                <Totals
                  label="Totals by course"
                  columns={["Course"]}
                  rows={data.courses.map((c) => ({
                    ...c,
                    key: c.id,
                    name: [c.code, c.name, c.term].filter(Boolean).join(" · "),
                    cells: [c.students],
                  }))}
                />
              </section>
            </>
          )}
          <Study study={data.study} smallest={data.smallest_group} />
          {error && (
            <p role="alert" className={ui.problem}>
              {error} These are the totals from before.
            </p>
          )}
        </>
      )}
    </>
  );
}
