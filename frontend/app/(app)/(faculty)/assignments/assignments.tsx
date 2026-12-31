"use client";

import { useSearchParams } from "next/navigation";
import AssignmentPage from "../teaching/assignment-page";
import Assignments from "../teaching/assignments";
import Courses, { OneCourse } from "../teaching/courses";

export default function AssignmentsOfCourses() {
  const query = useSearchParams();
  const id = Number(query.get("id"));
  const courseId = Number(query.get("course"));
  const studentId = Number(query.get("student"));
  if (id) {
    return (
      <OneCourse
        key={id}
        id={courseId}
        back={studentId ? `/assignments?course=${courseId}&id=${id}` : "/assignments"}
        backTo={studentId ? "All students" : "All assignments"}
      >
        {(course, { reload, update }) => (
          <AssignmentPage id={id} studentId={studentId} course={course} onChange={update} onSaved={reload} />
        )}
      </OneCourse>
    );
  }
  return (
    <Courses
      title="Assignments"
      lead="Click an assignment to see the work of your students, grade it and publish the results."
    >
      {(course, { update }) => <Assignments course={course} onChange={update} />}
    </Courses>
  );
}
