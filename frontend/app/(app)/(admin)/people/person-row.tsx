"use client";

import { useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import Picture from "@/components/picture";
import { Row } from "@/components/row";
import ui from "@/components/ui.module.css";
import type { Person } from "@/lib/api";
import { dateOf } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { RoleFields, roleDetails } from "./details";

const ROLES = { student: "Student", faculty: "Faculty", admin: "Administrator" };

type Props = { person: Person; onChange: (person: Person) => void };

function Edit({ person, onChange }: Props) {
  const { account, request } = useSession();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function run(work: () => Promise<string>) {
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      setMessage({ ok: true, text: await work() });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  const change = async (body: object) =>
    onChange(await request<Person>(`/admin/people/${person.id}`, "PATCH", body));

  function save(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    run(async () => {
      await change({ name: String(data.get("name")).trim(), ...roleDetails(person.role, data) });
      return "Saved.";
    });
  }

  return (
    <div className={admin.edit}>
      <form onSubmit={save} className={admin.form}>
        <label className={ui.field}>
          Full name
          <input name="name" required maxLength={100} defaultValue={person.name} autoComplete="off" />
        </label>
        <RoleFields role={person.role} person={person} />
        <div className={ui.row}>
          <button type="submit" disabled={busy} className={ui.primary}>
            Save
          </button>
        </div>
      </form>
      <div className={ui.row}>
        {person.active && person.can_sign_in && (
          <button
            type="button"
            className={ui.button}
            disabled={busy}
            onClick={() =>
              run(async () => {
                await request(`/admin/people/${person.id}/invite`, "POST");
                return `A password email is on its way to ${person.email}.`;
              })
            }
          >
            Send password email
          </button>
        )}
        {!person.active ? (
          <button
            type="button"
            className={ui.button}
            disabled={busy}
            onClick={() =>
              run(async () => {
                await change({ active: true });
                return "The account is on again.";
              })
            }
          >
            Switch account on
          </button>
        ) : (
          person.id !== account.id && (
            <Confirm
              label="Switch account off"
              question={
                person.role === "student"
                  ? `${person.name} will be signed out and cannot sign in. You can switch the account on again. After 90 days, their private study data (notes, files, chats, tasks and practice quizzes) is deleted for good. Marks and class results stay.`
                  : `${person.name} will be signed out and cannot sign in. Nothing is deleted, and you can switch the account on again.`
              }
              yes="Switch off"
              busy={busy}
              onYes={() =>
                run(async () => {
                  await change({ active: false });
                  return "The account is off.";
                })
              }
            />
          )
        )}
      </div>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </div>
  );
}

const about = (person: Person) =>
  [person.email, person.roll_number, person.programme, person.year && `Year ${person.year}`, person.department]
    .filter(Boolean)
    .join(" · ");

function Badges({ person }: { person: Person }) {
  return (
    <span className={ui.row}>
      {!person.active && <span className={`${ui.badge} ${ui.bad}`}>Switched off</span>}
      {!person.can_sign_in && <span className={ui.badge}>No sign-in yet</span>}
      <span className={ui.badge}>{ROLES[person.role]}</span>
    </span>
  );
}

export function PersonRow({ person }: { person: Person }) {
  return (
    <Row href={`/people?id=${person.id}`} name={person.name} about={about(person)}>
      <Badges person={person} />
    </Row>
  );
}

/** The student chose this photo, and classmates may see it. */
function Photo({ person, onChange }: Props) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  return (
    <section className={ui.card} aria-label="Photo">
      <h2>Photo</h2>
      <div className={ui.row}>
        <span className={admin.photo}>
          <Picture avatar="" photo={person.photo} />
        </span>
        <Confirm
          label="Remove photo"
          question={`The photo of ${person.name} will be deleted. They can choose a new one.`}
          yes="Remove"
          busy={busy}
          onYes={async () => {
            setBusy(true);
            setProblem("");
            try {
              onChange(await request<Person>(`/admin/people/${person.id}/photo`, "DELETE"));
            } catch (failed) {
              setProblem(explain(failed));
              setBusy(false);
            }
          }}
        />
      </div>
      {problem && (
        <p role="alert" className={ui.problem}>
          {problem}
        </p>
      )}
    </section>
  );
}

/** Everything about one person. */
export function PersonPage({ person, onChange }: Props) {
  return (
    <>
      <h1 className={ui.title}>{person.name}</h1>
      <p className={ui.lead}>{about(person)}</p>
      <Badges person={person} />
      {person.photo && <Photo person={person} onChange={onChange} />}
      {person.erase_on && <p className={ui.small}>Study data will be deleted on {dateOf(person.erase_on)}</p>}
      {person.erased_on && <p className={ui.small}>Study data was deleted on {dateOf(person.erased_on)}</p>}
      <section className={ui.card} aria-label={`Details of ${person.name}`}>
        <h2>Details</h2>
        <Edit person={person} onChange={onChange} />
      </section>
    </>
  );
}
