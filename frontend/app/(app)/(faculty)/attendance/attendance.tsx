"use client";

import { useState } from "react";
import admin from "@/components/admin.module.css";
import Section from "@/components/section";
import ui from "@/components/ui.module.css";
import { dateOf, today } from "@/lib/dates";
import Courses from "../teaching/courses";
import DayForm from "./day-form";

function CourseAttendance({ courseId }: { courseId: number }) {
  const [day, setDay] = useState(today);
  const [days, setDays] = useState<string[]>([]);
  return (
    <div className={admin.space}>
      <div className={ui.row}>
        <label className={ui.field}>
          Day of the class
          <input
            type="date"
            max={today()}
            value={day}
            onChange={(event) => event.target.value && setDay(event.target.value)}
          />
        </label>
      </div>
      <DayForm key={day} courseId={courseId} day={day} onDays={setDays} />
      {days.length > 0 && (
        <Section title={`Saved days (${days.length})`}>
          <div className={ui.row}>
            {days.map((saved) => (
              <button
                key={saved}
                type="button"
                className={ui.button}
                aria-pressed={saved === day}
                onClick={() => setDay(saved)}
              >
                {dateOf(saved)}
              </button>
            ))}
          </div>
        </Section>
      )}
    </div>
  );
}

export default function Attendance() {
  return (
    <Courses
      title="Attendance"
      lead="Choose the day, tick who was absent, and save. Each student sees their own attendance at once."
    >
      {(course) => <CourseAttendance courseId={course.id} />}
    </Courses>
  );
}
