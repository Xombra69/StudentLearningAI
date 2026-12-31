"use client";

import Link from "next/link";
import admin from "@/components/admin.module.css";
import type { TaughtCourse } from "@/lib/api";
import { plural } from "@/lib/dates";
import { useSession } from "@/lib/session";
import Courses from "./courses";

/** One line for each kind of work, with what still waits for the teacher. */
function lines(course: TaughtCourse) {
  const quizzes = course.quizzes ?? [];
  const hidden = (items: { recorded: number; published: number }[]) => {
    const count = items.filter((item) => item.published < item.recorded).length;
    return count > 0 && `${count} with unpublished results`;
  };
  const count = (state: string, text: string) => {
    const found = quizzes.filter((quiz) => quiz.state === state).length;
    return found > 0 && `${found} ${text}`;
  };
  return [
    { href: "/attendance", name: "Attendance", about: ["Mark who was absent from a class"] },
    { href: "/exams", name: "Exams", about: [plural(course.exams.length, "exam"), hidden(course.exams)] },
    {
      href: "/assignments",
      name: "Assignments",
      about: [plural(course.assignments.length, "assignment"), hidden(course.assignments)],
    },
    {
      href: "/class-quizzes",
      name: "Class quizzes",
      about: [
        `${quizzes.length} ${quizzes.length === 1 ? "quiz" : "quizzes"}`,
        count("draft", "to check and publish"),
        count("open", "open now"),
        count("closed", "with results to release"),
      ],
    },
    {
      href: "/support",
      name: "Student support",
      about: [course.support.length ? `${plural(course.support.length, "student")} may need support` : "Nobody is listed now"],
    },
    { href: "/practice", name: "Shared practice", about: ["From students who chose to share it"] },
  ];
}

export default function Teaching() {
  const { account } = useSession();
  return (
    <Courses
      title={`Hello, ${account.name}`}
      lead="These are the courses you teach. Students see a result only after you publish it."
    >
      {(course) => (
        <ul className={admin.list}>
          {lines(course).map((line) => (
            <li key={line.href} className={admin.who}>
              <Link href={line.href}>{line.name}</Link>
              <small>{line.about.filter(Boolean).join(" · ")}</small>
            </li>
          ))}
        </ul>
      )}
    </Courses>
  );
}
