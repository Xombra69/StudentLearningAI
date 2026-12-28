"use client";

import { useState } from "react";
import admin from "@/components/admin.module.css";
import Section from "@/components/section";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Account, Person } from "@/lib/api";
import { useLoad } from "@/lib/use-load";
import AddPerson from "./add-person";
import ImportPeople from "./import-people";
import PersonRow from "./person-row";

const AT_ONCE = 50;

const GROUPS = [
  { role: "all", name: "Everyone" },
  { role: "student", name: "Students" },
  { role: "faculty", name: "Faculty" },
  { role: "admin", name: "Administrators" },
] as const;

export default function People() {
  const { data, error, reload, update } = useLoad<Person[]>("/admin/people");
  const [role, setRole] = useState<Account["role"] | "all">("all");
  const [search, setSearch] = useState("");
  const [shown, setShown] = useState(AT_ONCE);

  const inGroup = (person: Person, group: string) => group === "all" || person.role === group;
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const found = (data ?? []).filter((person) => {
    const text = [person.name, person.email, person.roll_number, person.programme, person.department]
      .join(" ")
      .toLowerCase();
    return inGroup(person, role) && words.every((word) => text.includes(word));
  });

  const add = (person: Person) => update((old) => [person, ...old]);
  const replace = (person: Person) =>
    update((old) => old.map((p) => (p.id === person.id ? person : p)));

  return (
    <>
      <h1 className={ui.title}>People</h1>
      <p className={ui.lead}>
        Everyone who can use Study Assistant. A new person gets an email with a link for choosing
        their own password.
      </p>

      <section className={ui.card} aria-label="Add people">
        <h2>Add people</h2>
        <Section title="Add one person">
          <AddPerson onAdded={add} />
        </Section>
        <Section title="Import a list">
          {data ? <ImportPeople people={data} onAdded={add} /> : <p>Loading…</p>}
        </Section>
      </section>

      {data === null ? (
        error ? (
          <Problem text={error} onRetry={reload} />
        ) : (
          <p role="status">Loading the people…</p>
        )
      ) : (
        <section className={ui.card} aria-label="All people">
          <label className={ui.field}>
            Search by name, email, roll number, programme or department
            <input
              type="search"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setShown(AT_ONCE);
              }}
            />
          </label>
          <fieldset className={ui.chips}>
            <legend>Show</legend>
            {GROUPS.map((group) => (
              <label key={group.role}>
                <input
                  type="radio"
                  name="role"
                  checked={role === group.role}
                  onChange={() => {
                    setRole(group.role);
                    setShown(AT_ONCE);
                  }}
                />
                {group.name} ({data.filter((person) => inGroup(person, group.role)).length})
              </label>
            ))}
          </fieldset>
          <p role="status" className={ui.small}>
            {found.length === 0
              ? "Nobody matches."
              : `Showing ${Math.min(shown, found.length)} of ${found.length}`}
          </p>
          <ul className={admin.list}>
            {found.slice(0, shown).map((person) => (
              <PersonRow key={person.id} person={person} onChange={replace} />
            ))}
          </ul>
          {found.length > shown && (
            <button type="button" className={ui.button} onClick={() => setShown(shown + AT_ONCE)}>
              Show more
            </button>
          )}
        </section>
      )}
    </>
  );
}
