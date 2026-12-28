"use client";

import admin from "@/components/admin.module.css";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Course, CourseDetail } from "@/lib/api";
import { useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import CourseCard from "./course-card";
import CourseForm from "./course-form";

export default function Courses() {
  const { request } = useSession();
  const { data, error, reload, update } = useLoad<Course[]>("/admin/courses");

  return (
    <>
      <h1 className={ui.title}>Courses</h1>
      <p className={ui.lead}>
        Set up each course, the people in it, and its exams with their maximum marks. Faculty of the
        course will enter the marks.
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
        data.map((course) => (
          <CourseCard
            key={course.id}
            course={course}
            onChange={(changed) =>
              update((old) => old.map((c) => (c.id === changed.id ? changed : c)))
            }
            onDeleted={() => update((old) => old.filter((c) => c.id !== course.id))}
          />
        ))
      )}
    </>
  );
}
