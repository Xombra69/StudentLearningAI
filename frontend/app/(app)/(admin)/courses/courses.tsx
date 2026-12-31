"use client";

import { useRouter, useSearchParams } from "next/navigation";
import admin from "@/components/admin.module.css";
import { Row, Rows } from "@/components/row";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Course, Programme, ProgrammeDetail } from "@/lib/api";
import { plural } from "@/lib/dates";
import { useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import CoursePage, { aboutCourse } from "./course-card";
import ProgrammeForm from "./programme-form";
import ProgrammePage from "./programme-page";

// What the page calls a course is a "programme" in the code and the database, and its subjects
// are the "courses" that faculty teach

function Overview() {
  const { request } = useSession();
  const router = useRouter();
  const programmes = useLoad<Programme[]>("/admin/programmes");
  const courses = useLoad<Course[]>("/admin/courses");
  const error = programmes.error || courses.error;

  return (
    <>
      <h1 className={ui.title}>Courses</h1>
      <p className={ui.lead}>
        Design a course with its subjects. Students then register for it themselves, or you add them.
      </p>
      <section className={ui.card} aria-label="Add a course">
        <h2>Add a course</h2>
        <div className={admin.space}>
          <ProgrammeForm
            button="Add course"
            done="Added."
            onSave={async (values) => {
              const made = await request<ProgrammeDetail>("/admin/programmes", "POST", values);
              router.push(`/courses?id=${made.id}`); // its subjects come next
            }}
          />
        </div>
      </section>
      {programmes.data && courses.data ? (
        <>
          <section className={ui.card} aria-label="All courses">
            <h2>All courses</h2>
            {programmes.data.length === 0 && <p className={ui.small}>There are no courses yet. Add the first one above.</p>}
            <Rows label="Courses">
              {programmes.data.map((programme) => (
                <Row
                  key={programme.id}
                  href={`/courses?id=${programme.id}`}
                  name={programme.name}
                  about={`${plural(programme.subjects, "subject")} · ${plural(programme.students, "student")}`}
                >
                  <span className={programme.open ? `${ui.badge} ${ui.good}` : ui.badge}>
                    {programme.open ? "Registration open" : "Registration closed"}
                  </span>
                </Row>
              ))}
            </Rows>
          </section>
          {courses.data.length > 0 && (
            <section className={ui.card} aria-label="All subjects">
              <h2>All subjects</h2>
              <p className={ui.small}>Click a subject to set up its faculty and exams.</p>
              <Rows label="Subjects">
                {courses.data.map((course) => (
                  <Row key={course.id} href={`/courses?subject=${course.id}`} name={course.name} about={aboutCourse(course)} />
                ))}
              </Rows>
            </section>
          )}
        </>
      ) : error ? (
        <Problem
          text={error}
          onRetry={() => {
            programmes.reload();
            courses.reload();
          }}
        />
      ) : (
        <p role="status">Loading the courses…</p>
      )}
    </>
  );
}

export default function Courses() {
  const query = useSearchParams();
  const programmeId = Number(query.get("id"));
  const courseId = Number(query.get("subject"));
  if (courseId) {
    return (
      <CoursePage key={courseId} id={courseId} programmeId={programmeId} examId={Number(query.get("exam"))} />
    );
  }
  if (programmeId) return <ProgrammePage key={programmeId} id={programmeId} />;
  return <Overview />;
}
