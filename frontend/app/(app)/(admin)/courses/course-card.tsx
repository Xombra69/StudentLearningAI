"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import admin from "@/components/admin.module.css";
import Back from "@/components/back";
import Confirm from "@/components/confirm";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Course, CourseDetail, CoursePeopleAdded, ProgrammeDetail } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import CourseForm from "./course-form";
import People from "./course-people";
import Exams, { ExamForm } from "./exams";

export const aboutCourse = (course: Course) =>
  [course.code, course.term, plural(course.students, "student"), `${course.faculty} faculty`]
    .filter(Boolean)
    .join(" · ");

type DeleteProps = { course: Course; programmeId: number; onDone: () => void };

function Delete({ course, programmeId, onDone }: DeleteProps) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove(path: string) {
    setBusy(true);
    setError("");
    try {
      await request<ProgrammeDetail | void>(path, "DELETE");
      onDone();
    } catch (problem) {
      setError(explain(problem));
      setBusy(false);
    }
  }

  return (
    <div className={admin.edit}>
      {programmeId > 0 && (
        <Confirm
          label="Take out of this course"
          question={`Take ${course.name} out of the course? The subject and everybody in it stay.`}
          yes="Take out"
          busy={busy}
          onYes={() => remove(`/admin/programmes/${programmeId}/subjects/${course.id}`)}
        />
      )}
      <Confirm
        label="Delete subject"
        question={`Delete ${course.code}? This works only while it has no people and no exams.`}
        yes="Delete"
        busy={busy}
        onYes={() => remove(`/admin/courses/${course.id}`)}
      />
      <p role="alert" className={ui.problem}>
        {error}
      </p>
    </div>
  );
}

type Props = { id: number; programmeId: number; examId: number };

/** Everything about one subject, or about one exam of it. */
export default function CoursePage({ id, programmeId, examId }: Props) {
  const { request } = useSession();
  const router = useRouter();
  const path = `/admin/courses/${id}`;
  const { data: course, error, reload, update } = useLoad<CourseDetail>(path);
  const up = programmeId ? `/courses?id=${programmeId}` : "/courses";
  const here = `/courses?${programmeId ? `id=${programmeId}&` : ""}subject=${id}`;
  const replace = (changed: CourseDetail) => update(() => changed);

  if (!course) {
    return (
      <>
        <Back href={up}>{programmeId ? "Back to the course" : "All courses"}</Back>
        <h1 className={ui.title}>Subject</h1>
        {error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading the subject…</p>}
      </>
    );
  }
  if (examId) {
    const exam = course.exams.find((e) => e.id === examId);
    return (
      <>
        <Back href={here}>{course.name}</Back>
        <h1 className={ui.title}>{exam?.name ?? "Exam"}</h1>
        {exam ? (
          <section className={ui.card} aria-label="Change this exam">
            <h2>Change this exam</h2>
            <ExamForm course={course} exam={exam} onChange={replace} onDeleted={() => router.replace(here)} />
          </section>
        ) : (
          <p role="status">This exam is no longer here.</p>
        )}
      </>
    );
  }
  return (
    <>
      <Back href={up}>{programmeId ? "Back to the course" : "All courses"}</Back>
      <h1 className={ui.title}>{course.name}</h1>
      <p className={ui.lead}>{aboutCourse(course)}</p>
      <Exams course={course} programmeId={programmeId} onChange={replace} />
      <People<CourseDetail>
        of={course}
        name={course.name}
        path={path}
        roles={["faculty", "student"]}
        onAdd={async (emails) => {
          const answer = await request<CoursePeopleAdded>(`${path}/people`, "POST", { emails });
          return { changed: answer.course, problems: answer.problems };
        }}
        onChange={replace}
      />
      <section className={ui.card} aria-label="Change this subject">
        <h2>Change this subject</h2>
        <div className={admin.space}>
          <CourseForm
            course={course}
            button="Save"
            done="Saved."
            onSave={async (values) => replace(await request<CourseDetail>(path, "PUT", values))}
          />
        </div>
        <Delete course={course} programmeId={programmeId} onDone={() => router.replace(up)} />
      </section>
    </>
  );
}
