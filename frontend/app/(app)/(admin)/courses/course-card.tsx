"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import admin from "@/components/admin.module.css";
import Back from "@/components/back";
import Confirm from "@/components/confirm";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Course, CourseDetail } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import CourseForm from "./course-form";
import CoursePeople from "./course-people";
import Exams, { ExamForm } from "./exams";

type Props = {
  course: Course;
  onChange: (course: Course) => void;
  onDeleted: () => void;
};

export const aboutCourse = (course: Course) =>
  [course.code, course.term, plural(course.students, "student"), `${course.faculty} faculty`]
    .filter(Boolean)
    .join(" · ");

function Delete({ course, onDeleted }: Omit<Props, "onChange">) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    setBusy(true);
    setError("");
    try {
      await request(`/admin/courses/${course.id}`, "DELETE");
      onDeleted();
    } catch (problem) {
      setError(explain(problem));
      setBusy(false);
    }
  }

  return (
    <div className={admin.edit}>
      <Confirm
        label="Delete course"
        question={`Delete ${course.code}? This works only while it has no people and no exams.`}
        yes="Delete"
        busy={busy}
        onYes={remove}
      />
      <p role="alert" className={ui.problem}>
        {error}
      </p>
    </div>
  );
}

/** Everything about one course, or about one exam of it. */
export default function CoursePage({ course, examId, onChange, onDeleted }: Props & { examId: number }) {
  const { request } = useSession();
  const router = useRouter();
  const { data, error, reload, update } = useLoad<CourseDetail>(`/admin/courses/${course.id}`);
  const back = `/courses?id=${course.id}`;
  const replace = (changed: CourseDetail) => {
    update(() => changed);
    onChange(changed);
  };

  if (examId) {
    const exam = data?.exams.find((e) => e.id === examId);
    return (
      <>
        <Back href={back}>{course.code}</Back>
        <h1 className={ui.title}>{exam?.name ?? "Exam"}</h1>
        {exam && data ? (
          <section className={ui.card} aria-label="Change this exam">
            <h2>Change this exam</h2>
            <ExamForm course={data} exam={exam} onChange={replace} onDeleted={() => router.replace(back)} />
          </section>
        ) : error ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">{data ? "This exam is no longer here." : "Loading the exam…"}</p>
        )}
      </>
    );
  }
  return (
    <>
      <Back href="/courses">All courses</Back>
      <h1 className={ui.title}>{course.name}</h1>
      <p className={ui.lead}>{aboutCourse(course)}</p>
      {data ? (
        <>
          <Exams course={data} onChange={replace} />
          <CoursePeople course={data} onChange={replace} />
        </>
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading the course…</p>
      )}
      <section className={ui.card} aria-label="Change this course">
        <h2>Change this course</h2>
        <div className={admin.space}>
          <CourseForm
            course={course}
            button="Save"
            done="Saved."
            onSave={async (values) =>
              replace(await request<CourseDetail>(`/admin/courses/${course.id}`, "PUT", values))
            }
          />
        </div>
        <Delete course={course} onDeleted={onDeleted} />
      </section>
    </>
  );
}
