"use client";

import { useState } from "react";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import ui from "@/components/ui.module.css";
import type { CourseMember, CoursePeopleAdded, Person } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";

const SUGGESTIONS = 8;
const MOST_AT_ONCE = 500;

type Props<Group> = {
  of: Group;
  name: string;
  path: string;
  roles: ("faculty" | "student")[];
  onAdd: (emails: string[]) => Promise<{ changed: Group; problems: CoursePeopleAdded["problems"] }>;
  onChange: (group: Group) => void;
};

/** The people of a subject, or the students of a course. */
export default function People<Group extends { people: CourseMember[] }>({
  of, name, path, roles, onAdd, onChange,
}: Props<Group>) {
  const { request } = useSession();
  const everyone = useLoad<Person[]>("/admin/people");
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const members = new Set(of.people.map((person) => person.id));
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const found = words.length
    ? (everyone.data ?? []).filter((person) => {
        const text = [person.name, person.email, person.roll_number, person.programme,
          person.year && `year ${person.year}`, person.department].join(" ").toLowerCase();
        return (
          (roles as string[]).includes(person.role) && person.active && !members.has(person.id) &&
          words.every((word) => text.includes(word))
        );
      })
    : [];

  async function run(work: () => Promise<Group>) {
    setBusy(true);
    setError("");
    try {
      onChange(await work());
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  const add = (people: Person[]) =>
    run(async () => {
      const answer = await onAdd(people.map((person) => person.email));
      if (answer.problems.length > 0) {
        setError(answer.problems.map((p) => `${p.email}: ${p.message}`).join(" "));
      }
      return answer.changed;
    });

  const remove = (person: CourseMember) =>
    run(() => request<Group>(`${path}/people/${person.id}`, "DELETE"));

  const groups = roles.map((role) => ({
    name: role === "faculty" ? "Faculty" : "Students",
    people: of.people.filter((p) => p.role === role),
  }));

  return (
    <section className={ui.card} aria-label={`People of ${name}`}>
      <h2>People</h2>
      <label className={ui.field}>
        Find someone to add: name, email, roll number, programme or department
        <input type="search" value={search} onChange={(event) => setSearch(event.target.value)} />
      </label>
      {everyone.error && <p role="alert" className={ui.problem}>{everyone.error}</p>}
      {words.length > 0 && everyone.data && (
        <>
          <ul className={admin.list} aria-label="Found">
            {found.slice(0, SUGGESTIONS).map((person) => (
              <li key={person.id} className={admin.line}>
                <span className={admin.who}>
                  {person.name}
                  <small>
                    {person.role === "faculty" ? "Faculty" : "Student"} · {person.email}
                  </small>
                </span>
                <button
                  type="button"
                  className={ui.button}
                  disabled={busy}
                  aria-label={`Add ${person.name}`}
                  onClick={() => add([person])}
                >
                  Add
                </button>
              </li>
            ))}
          </ul>
          <p role="status" className={ui.small}>
            {found.length === 0
              ? "Nobody else matches. New people are added on the People page."
              : found.length > SUGGESTIONS
                ? `And ${found.length - SUGGESTIONS} more.`
                : ""}
          </p>
          {found.length > 1 && found.length <= MOST_AT_ONCE && (
            <Confirm
              key={search}
              label={`Add all ${found.length}`}
              question={`Add all ${found.length} people who match “${search.trim()}” to ${name}?`}
              yes="Add them"
              busy={busy}
              onYes={() => add(found)}
            />
          )}
        </>
      )}
      <p role="alert" className={ui.problem}>
        {error}
      </p>
      {groups.map((group) => (
        <div key={group.name}>
          <h4 className={admin.part}>
            {group.name} ({group.people.length})
          </h4>
          <ul className={admin.list} aria-label={group.name}>
            {group.people.map((person) => (
              <li key={person.id} className={admin.line}>
                <span className={admin.who}>
                  {person.name}
                  <small>
                    {[person.roll_number, person.email, !person.active && "switched off"]
                      .filter(Boolean)
                      .join(" · ")}
                  </small>
                </span>
                <Confirm
                  label="Remove"
                  question={`Remove ${person.name} from ${name}? Their account stays.`}
                  yes="Remove"
                  busy={busy}
                  onYes={() => remove(person)}
                />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}
