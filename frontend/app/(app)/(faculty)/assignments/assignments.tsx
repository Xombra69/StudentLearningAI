"use client";

import Assignments from "../teaching/assignments";
import Courses from "../teaching/courses";

export default function AssignmentsOfCourses() {
  return (
    <Courses title="Assignments" lead="Set work, record who handed it in, and publish the results.">
      {(course, { reload, update }) => (
        <Assignments course={course} onChange={update} onSaved={reload} />
      )}
    </Courses>
  );
}
