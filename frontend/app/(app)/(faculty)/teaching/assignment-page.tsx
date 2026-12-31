"use client";

import { useRouter } from "next/navigation";
import ui from "@/components/ui.module.css";
import type { TaughtCourse } from "@/lib/api";
import { aboutAssignment, AssignmentForm } from "./assignments";
import HandInsForm from "./hand-ins-form";
import { Recorded } from "./register";

type Props = {
  id: number;
  course: TaughtCourse;
  onChange: (course: TaughtCourse) => void;
  onSaved: () => void;
};

/** Everything about one assignment. */
export default function AssignmentPage({ id, course, onChange, onSaved }: Props) {
  const router = useRouter();
  const assignment = course.assignments.find((a) => a.id === id);
  if (!assignment) return <p className={ui.card}>This assignment is no longer here.</p>;
  return (
    <>
      <h1 className={ui.title}>{assignment.title}</h1>
      <p className={ui.lead}>
        {course.code} · {aboutAssignment(assignment)}
      </p>
      <Recorded item={assignment} students={course.students} />
      <section className={ui.card} aria-label="Hand-ins">
        <h2>Hand-ins</h2>
        {/* A new maximum changes which boxes are shown */}
        <HandInsForm key={assignment.max_marks} assignment={assignment} onSaved={onSaved} />
      </section>
      <section className={ui.card} aria-label="Change this assignment">
        <h2>Change this assignment</h2>
        <AssignmentForm
          course={course}
          assignment={assignment}
          onChange={onChange}
          onDeleted={() => router.replace("/assignments")}
        />
      </section>
    </>
  );
}
