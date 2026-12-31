"use client";

import { useRouter } from "next/navigation";
import { useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import Back from "@/components/back";
import Confirm from "@/components/confirm";
import { Row, Rows } from "@/components/row";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Course, ProgrammeDetail, ProgrammeStudentsAdded } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import { aboutCourse } from "./course-card";
import CourseForm from "./course-form";
import People from "./course-people";
import ProgrammeForm from "./programme-form";

type Props = { programme: ProgrammeDetail; onChange: (programme: ProgrammeDetail) => void };

/** Chooses from the subjects that are not in this course, such as one that two courses share. */
function ExistingSubject({ programme, onChange }: Props) {
  const { request } = useSession();
  const { data, reload } = useLoad<Course[]>("/admin/courses");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const others = data?.filter((c) => !programme.subject_list.some((s) => s.id === c.id)) ?? [];
  if (others.length === 0) return null;

  async function add(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const id = new FormData(event.currentTarget).get("subject");
    setBusy(true);
    setError("");
    try {
      onChange(await request<ProgrammeDetail>(`/admin/programmes/${programme.id}/subjects/${id}`, "PUT"));
      reload();
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  return (
    <>
      <h3 className={admin.part}>Or use a subject you already have</h3>
      <form onSubmit={add} className={ui.row}>
        <label className={ui.field}>
          Subject
          <select name="subject">
            {others.map((course) => (
              <option key={course.id} value={course.id}>
                {[course.code, course.name, course.term].filter(Boolean).join(" · ")}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" disabled={busy} className={ui.button}>
          Add this subject
        </button>
      </form>
      <p role="alert" className={ui.problem}>
        {error}
      </p>
    </>
  );
}

function Delete({ programme }: { programme: ProgrammeDetail }) {
  const { request } = useSession();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  return (
    <div className={admin.edit}>
      <Confirm
        label="Delete course"
        question={`Delete ${programme.name}? This works only while no student is registered. Its subjects stay.`}
        yes="Delete"
        busy={busy}
        onYes={async () => {
          setBusy(true);
          setError("");
          try {
            await request(`/admin/programmes/${programme.id}`, "DELETE");
            router.replace("/courses");
          } catch (problem) {
            setError(explain(problem));
            setBusy(false);
          }
        }}
      />
      <p role="alert" className={ui.problem}>
        {error}
      </p>
    </div>
  );
}

/** One course: its subjects, its students and whether registration is open. */
export default function ProgrammePage({ id }: { id: number }) {
  const { request } = useSession();
  const path = `/admin/programmes/${id}`;
  const { data, error, reload, update } = useLoad<ProgrammeDetail>(path);
  const replace = (changed: ProgrammeDetail) => update(() => changed);

  return (
    <>
      <Back href="/courses">All courses</Back>
      {!data ? (
        <>
          <h1 className={ui.title}>Course</h1>
          {error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading the course…</p>}
        </>
      ) : (
        <>
          <h1 className={ui.title}>{data.name}</h1>
          <p className={ui.lead}>
            {plural(data.subjects, "subject")} · {plural(data.students, "student")} · registration is{" "}
            {data.open ? "open" : "closed"}
          </p>
          <section className={ui.card} aria-label="Subjects">
            <h2>Subjects</h2>
            <p className={ui.small}>
              {data.subject_list.length === 0
                ? "Add the subjects of this course. Students see the course once it has one."
                : "Click a subject to set up its faculty and exams."}
            </p>
            <Rows>
              {data.subject_list.map((course) => (
                <Row
                  key={course.id}
                  href={`/courses?id=${id}&subject=${course.id}`}
                  name={course.name}
                  about={aboutCourse(course)}
                />
              ))}
            </Rows>
            <h3 className={admin.part}>Add a subject</h3>
            {data.students > 0 && (
              <p className={ui.small}>Students who are already registered get it too.</p>
            )}
            <CourseForm
              button="Add subject"
              done="Added."
              onSave={async (values) => replace(await request<ProgrammeDetail>(`${path}/subjects`, "POST", values))}
            />
            <ExistingSubject programme={data} onChange={replace} />
          </section>
          <People<ProgrammeDetail>
            of={data}
            name={data.name}
            path={path}
            roles={["student"]}
            onAdd={async (emails) => {
              const answer = await request<ProgrammeStudentsAdded>(`${path}/people`, "POST", { emails });
              return { changed: answer.programme, problems: answer.problems };
            }}
            onChange={replace}
          />
          <section className={ui.card} aria-label="Change this course">
            <h2>Change this course</h2>
            <div className={admin.space}>
              <ProgrammeForm
                key={`${data.name}/${data.open}`}
                programme={data}
                button="Save"
                done="Saved."
                onSave={async ({ name, open }) =>
                  replace(await request<ProgrammeDetail>(path, "PUT", { name, open }))
                }
              />
            </div>
            <Delete programme={data} />
          </section>
        </>
      )}
    </>
  );
}
