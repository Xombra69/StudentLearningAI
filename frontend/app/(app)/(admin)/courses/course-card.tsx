"use client";

import { useState } from "react";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import Section from "@/components/section";
import ui from "@/components/ui.module.css";
import type { Course, CourseDetail } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import CourseForm from "./course-form";
import CoursePeople from "./course-people";
import Exams from "./exams";

type Props = {
  course: Course;
  onChange: (course: Course) => void;
  onDeleted: () => void;
};

function Inside({ course, onChange }: Omit<Props, "onDeleted">) {
  const { data, error, update } = useLoad<CourseDetail>(`/admin/courses/${course.id}`);
  if (!data) return <p role="status">{error || "Loading the course…"}</p>;
  const replace = (changed: CourseDetail) => {
    update(() => changed);
    onChange(changed);
  };
  return (
    <>
      <Exams course={data} onChange={replace} />
      <CoursePeople course={data} onChange={replace} />
    </>
  );
}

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
    <div className={admin.space}>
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

export default function CourseCard({ course, onChange, onDeleted }: Props) {
  const { request } = useSession();
  return (
    <section className={ui.card} aria-label={`${course.code} ${course.name}`}>
      <h2>
        {course.code} · {course.name}
      </h2>
      <p className={ui.small}>
        {[course.term, plural(course.students, "student"), `${course.faculty} faculty`]
          .filter(Boolean)
          .join(" · ")}
      </p>
      <Section title="Exams and people">
        <Inside course={course} onChange={onChange} />
      </Section>
      <Section title="Change or delete this course">
        <CourseForm
          course={course}
          button="Save"
          done="Saved."
          onSave={async (values) =>
            onChange(await request<CourseDetail>(`/admin/courses/${course.id}`, "PUT", values))
          }
        />
        <Delete course={course} onDeleted={onDeleted} />
      </Section>
    </section>
  );
}
