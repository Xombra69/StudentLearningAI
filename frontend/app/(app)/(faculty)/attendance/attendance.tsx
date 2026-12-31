"use client";

import { useState } from "react";
import admin from "@/components/admin.module.css";
import ui from "@/components/ui.module.css";
import { dateOf, today } from "@/lib/dates";
import { mayLeave } from "@/lib/unsaved";
import Courses from "../teaching/courses";
import DayForm from "./day-form";

const DAYS_SHOWN = 10;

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
            onChange={(event) => event.target.value && mayLeave() && setDay(event.target.value)}
          />
        </label>
      </div>
      <DayForm key={day} courseId={courseId} day={day} onDays={setDays} />
      {days.length > 0 && (
        <>
          <h3>Saved days</h3>
          <div className={ui.row}>
            {days.slice(0, DAYS_SHOWN).map((saved) => (
              <button
                key={saved}
                type="button"
                className={ui.button}
                aria-pressed={saved === day}
                onClick={() => mayLeave() && setDay(saved)}
              >
                {dateOf(saved)}
              </button>
            ))}
          </div>
          {days.length > DAYS_SHOWN && (
            <p className={ui.small}>For one of the {days.length - DAYS_SHOWN} earlier days, use the date box above.</p>
          )}
        </>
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
