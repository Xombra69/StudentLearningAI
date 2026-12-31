"use client";

import { useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import ui from "@/components/ui.module.css";
import type { Account, NewPerson } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import { RoleFields, roleDetails } from "./details";

export default function AddPerson({ onAdded }: { onAdded: (person: NewPerson) => void }) {
  const { request } = useSession();
  const [role, setRole] = useState<Account["role"]>("student");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function add(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      const person = await request<NewPerson>("/admin/people", "POST", {
        name: String(data.get("name")).trim(),
        email: String(data.get("email")).trim(),
        role,
        ...roleDetails(role, data),
      });
      onAdded(person);
      form.reset();
      setMessage(
        person.email_sent
          ? { ok: true, text: `${person.name} was added. The email is on its way.` }
          : {
              ok: false,
              text: `${person.name} was added, but the email could not be sent. Open their details below to send it again.`,
            },
      );
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return (
    <form onSubmit={add} className={admin.form}>
      <div className={admin.fields}>
        <label className={ui.field}>
          Role
          <select value={role} onChange={(event) => setRole(event.target.value as Account["role"])}>
            <option value="student">Student</option>
            <option value="faculty">Faculty</option>
            <option value="admin">Administrator</option>
          </select>
        </label>
        <label className={ui.field}>
          Full name
          <input name="name" required maxLength={100} autoComplete="off" />
        </label>
        <label className={ui.field}>
          Email address
          <input name="email" type="email" required maxLength={254} autoComplete="off" />
        </label>
      </div>
      <RoleFields key={role} role={role} />
      {role === "admin" && (
        <p className={ui.small}>
          An administrator can add and switch off anyone, and change every course and subject.
        </p>
      )}
      <div className={ui.row}>
        <button type="submit" disabled={busy} className={ui.primary}>
          {busy ? "Adding…" : "Add person"}
        </button>
      </div>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </form>
  );
}
