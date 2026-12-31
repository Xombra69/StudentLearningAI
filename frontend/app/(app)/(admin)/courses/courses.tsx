"use client";

import { useRouter, useSearchParams } from "next/navigation";
import admin from "@/components/admin.module.css";
import Back from "@/components/back";
import { Row, Rows } from "@/components/row";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Course, CourseDetail } from "@/lib/api";
import { useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import CoursePage, { aboutCourse } from "./course-card";
import CourseForm from "./course-form";

export default function Courses() {
  const { request } = useSession();
  const { data, error, reload, update } = useLoad<Course[]>("/admin/courses");
  const router = useRouter();
  const query = useSearchParams();
  const id = Number(query.get("id"));

  if (id) {
    const course = data?.find((c) => c.id === id);
    if (course) {
      return (
        <CoursePage
          key={id}
          course={course}
          examId={Number(query.get("exam"))}
          onChange={(changed) => update((old) => old.map((c) => (c.id === changed.id ? changed : c)))}
          onDeleted={() => {
            router.replace("/courses");
            update((old) => old.filter((c) => c.id !== id));
          }}
        />
      );
    }
    return (
      <>
        <Back href="/courses">All courses</Back>
        {error && !data ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">{data ? "This course is no longer here." : "Loading the course…"}</p>
        )}
      </>
    );
  }

  return (
    <>
      <h1 className={ui.title}>Courses</h1>
      <p className={ui.lead}>
        Click a course to set up its people and its exams. Faculty of the course enter the marks.
      </p>

      <section className={ui.card} aria-label="Add a course">
        <h2>Add a course</h2>
        <div className={admin.space}>
          <CourseForm
            button="Add course"
            done="Added."
            onSave={async (values) => {
              const made = await request<CourseDetail>("/admin/courses", "POST", values);
              update((old) => [made, ...old]);
            }}
          />
        </div>
      </section>

      {data === null ? (
        error ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">Loading the courses…</p>
        )
      ) : data.length === 0 ? (
        <p className={ui.card}>There are no courses yet. Add the first one above.</p>
      ) : (
        <Rows label="Courses">
          {data.map((course) => (
            <Row key={course.id} href={`/courses?id=${course.id}`} name={course.name} about={aboutCourse(course)} />
          ))}
        </Rows>
      )}
    </>
  );
}
