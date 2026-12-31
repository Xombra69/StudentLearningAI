"use client";

import { useSearchParams } from "next/navigation";
import { Row, Rows } from "@/components/row";
import ui from "@/components/ui.module.css";
import type { TaughtExam } from "@/lib/api";
import { dateOf } from "@/lib/dates";
import Courses, { OneCourse } from "../teaching/courses";
import MarksForm from "../teaching/marks-form";
import { Recorded } from "../teaching/register";

const about = (exam: TaughtExam) =>
  [exam.type, `out of ${exam.max_marks}`, exam.exam_date && dateOf(exam.exam_date)].filter(Boolean).join(" · ");

export default function Exams() {
  const query = useSearchParams();
  const id = Number(query.get("id"));
  if (id) {
    return (
      <OneCourse key={id} id={Number(query.get("course"))} back="/exams" backTo="All exams">
        {(course, { reload }) => {
          const exam = course.exams.find((e) => e.id === id);
          if (!exam) return <p className={ui.card}>This exam is no longer here.</p>;
          return (
            <>
              <h1 className={ui.title}>{exam.name}</h1>
              <p className={ui.lead}>
                {course.code} · {about(exam)}
              </p>
              <Recorded item={exam} students={course.students} />
              <section className={ui.card} aria-label={`Marks of ${exam.name}`}>
                <h2>Marks</h2>
                <MarksForm exam={exam} onSaved={reload} />
              </section>
            </>
          );
        }}
      </OneCourse>
    );
  }
  return (
    <Courses title="Exams" lead="Click an exam to enter its marks and publish them. An administrator sets up the exams.">
      {(course) =>
        course.exams.length === 0 ? (
          <p className={ui.small}>No exams yet. An administrator sets them up.</p>
        ) : (
          <Rows>
            {course.exams.map((exam) => (
              <Row key={exam.id} href={`/exams?course=${course.id}&id=${exam.id}`} name={exam.name} about={about(exam)}>
                <Recorded item={exam} students={course.students} />
              </Row>
            ))}
          </Rows>
        )
      }
    </Courses>
  );
}
