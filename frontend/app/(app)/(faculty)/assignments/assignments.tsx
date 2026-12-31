"use client";

import { useSearchParams } from "next/navigation";
import AssignmentPage from "../teaching/assignment-page";
import Assignments from "../teaching/assignments";
import Courses, { OneCourse } from "../teaching/courses";

export default function AssignmentsOfCourses() {
  const query = useSearchParams();
  const id = Number(query.get("id"));
  if (id) {
    return (
      <OneCourse key={id} id={Number(query.get("course"))} back="/assignments" backTo="All assignments">
        {(course, { reload, update }) => (
          <AssignmentPage id={id} course={course} onChange={update} onSaved={reload} />
        )}
      </OneCourse>
    );
  }
  return (
    <Courses
      title="Assignments"
      lead="Click an assignment to record who handed it in, publish the results or change it."
    >
      {(course, { update }) => <Assignments course={course} onChange={update} />}
    </Courses>
  );
}
