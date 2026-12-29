"use client";

import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { CourseName } from "@/lib/api";
import { useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import CourseCard from "./course-card";

export default function Teaching() {
  const { account } = useSession();
  const { data, error, reload } = useLoad<CourseName[]>("/teaching/courses");

  return (
    <>
      <h1 className={ui.title}>Hello, {account.name}</h1>
      <p className={ui.lead}>
        These are the courses you teach. Enter marks, assignments and class quizzes here. Students see a result only
        after you publish it.
      </p>
      {data === null ? (
        error ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">Loading your courses…</p>
        )
      ) : data.length === 0 ? (
        <p className={ui.card}>
          You are not in any course yet. An administrator can add you to your courses.
        </p>
      ) : (
        data.map((course) => <CourseCard key={course.id} course={course} />)
      )}
    </>
  );
}
