"use client";

import { useState } from "react";
import { explain, useSession } from "./session";
import { useLoad } from "./use-load";

type Register<Student> = { students: (Student & { id: number; published: boolean })[] };

/** A list of students where faculty change several rows and then save them together.
 * `path` is the exam or assignment, `list` the name of its register. */
export function useRegister<Student, Edit>(
  path: string,
  list: string,
  toEdit: (student: Student) => Edit,
  toEntry: (edit: Edit) => object,
  onSaved: () => void,
) {
  const { request } = useSession();
  const { data, error, update } = useLoad<Register<Student>>(`${path}/${list}`);
  const [edits, setEdits] = useState<Record<number, Edit>>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  const students = data?.students ?? [];
  const same = (a: Edit, b: Edit) => JSON.stringify(a) === JSON.stringify(b);
  const changed = students.filter((s) => edits[s.id] && !same(edits[s.id], toEdit(s)));

  async function send(method: string, url: string, body: object, done: string) {
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      const saved = await request<Register<Student>>(url, method, body);
      update(() => saved);
      setEdits({});
      setMessage({ ok: true, text: done });
      onSaved();
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return {
    students,
    loaded: data !== null,
    error,
    busy,
    message,
    changed: changed.length,
    published: students.filter((s) => s.published).length,
    editOf: (student: Student & { id: number }) => edits[student.id] ?? toEdit(student),
    edit: (id: number, value: Edit) => setEdits((old) => ({ ...old, [id]: value })),
    save: () =>
      send(
        "PUT",
        `${path}/${list}`,
        { entries: changed.map((s) => ({ student_id: s.id, ...toEntry(edits[s.id]) })) },
        "Saved.",
      ),
    publish: (published: boolean) =>
      send(
        "POST",
        `${path}/publish`,
        { published },
        published ? "Students can see these results now." : "Hidden from students again.",
      ),
  };
}
