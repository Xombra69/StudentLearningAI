"use client";

import { useRouter } from "next/navigation";
import Section from "@/components/section";
import ui from "@/components/ui.module.css";
import type { TaughtCourse } from "@/lib/api";
import { aboutAssignment, AssignmentForm } from "./assignments";
import ExtendDeadline from "./extend-deadline";
import HandIns from "./hand-ins";
import QuestionFiles from "./question-files";
import { Recorded } from "./register";

type Props = {
  id: number;
  studentId: number; // to see the work of one student
  course: TaughtCourse;
  onChange: (course: TaughtCourse) => void;
  onSaved: () => void;
};

/** Everything about one assignment. */
export default function AssignmentPage({ id, studentId, course, onChange, onSaved }: Props) {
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
      <Section title="Extend deadline">
        <ExtendDeadline assignment={assignment} onChange={onChange} />
      </Section>
      <section className={ui.card} aria-label="Student work">
        <h2>Student work</h2>
        <p className={ui.small}>Click a student to open their work here, mark it and grade it.</p>
        <HandIns
          assignment={assignment}
          href={`/assignments?course=${course.id}&id=${id}`}
          studentId={studentId}
          onSaved={onSaved}
        />
      </section>
      <section className={ui.card} aria-label="Question files">
        <h2>Question files</h2>
        <p className={ui.small}>Your students see these with the instructions.</p>
        <QuestionFiles assignment={assignment} onChange={onChange} />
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
