"use client";

import { useEffect, useRef, useState } from "react";
import admin from "@/components/admin.module.css";
import ui from "@/components/ui.module.css";
import { ApiError, type Course, type CoursePeopleAdded, type NewPerson, type Person, type Programme } from "@/lib/api";
import { plural } from "@/lib/dates";
import { MOST_ROWS, readPeople, textOf, type Row } from "@/lib/people-file";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";

const LARGEST_FILE = 1_000_000; // bytes
const EXAMPLE = "Name, Email, Roll number, Programme, Year\nAsha Rao, asha@example.com, 21A1, BSc, 2";

type Props = { people: Person[]; onAdded: (person: NewPerson) => void };
type Result = { ok: boolean; text: string };

export default function ImportPeople({ people, onAdded }: Props) {
  const { request } = useSession();
  const programmes = useLoad<Programme[]>("/admin/programmes");
  const subjects = useLoad<Course[]>("/admin/courses");
  const [text, setText] = useState("");
  const [role, setRole] = useState<"student" | "faculty">("student");
  const [groupId, setGroupId] = useState("");
  const [rows, setRows] = useState<Row[] | null>(null);
  const [results, setResults] = useState<Record<string, Result>>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });
  // Leaving the page or signing out stops the import. Doing it again carries on
  const running = useRef(false);
  useEffect(() => () => void (running.current = false), []);

  // Students join a course with all its subjects, and faculty the subject they teach
  const groups: { id: number; name: string }[] =
    role === "student"
      ? (programmes.data ?? [])
      : (subjects.data ?? []).map(({ id, code, name, term }) => ({
          id,
          name: [code, name, term].filter(Boolean).join(" · "),
        }));

  const existing = new Map(people.map((person) => [person.email, person]));
  function stateOf(row: Row): Result & { add: boolean } {
    const result = results[row.email];
    if (row.problem) return { add: false, ok: false, text: row.problem };
    if (result) return { add: !result.ok, ...result };
    const person = existing.get(row.email);
    if (!person) return { add: true, ok: true, text: "Will be added" };
    return person.role === role
      ? { add: false, ok: true, text: "Already has an account" }
      : { add: false, ok: false, text: "Already has an account with another role" };
  }

  function forget() {
    setRows(null);
    setResults({});
    setMessage({ ok: true, text: "" });
  }

  function check(list: string) {
    forget();
    try {
      setRows(readPeople(list));
    } catch (problem) {
      setMessage({ ok: false, text: (problem as Error).message });
    }
  }

  async function choose(file: File | undefined) {
    if (!file) return;
    if (file.size > LARGEST_FILE || /\.xlsx?$/i.test(file.name)) {
      forget();
      setMessage({
        ok: false,
        text: "Choose a CSV file under 1 MB. In Excel, use Save As and pick CSV.",
      });
      return;
    }
    const list = await textOf(file);
    setText(list);
    check(list);
  }

  async function start(list: Row[]) {
    running.current = true;
    setBusy(true);
    setMessage({ ok: true, text: "" });
    const ready = list.filter((row) => !stateOf(row).add && stateOf(row).ok).map((row) => row.email);
    const waiting = list.filter((row) => stateOf(row).add);
    let added = 0;
    let unsent = 0;
    let refused = 0;
    let stopped = "";
    for (const [index, row] of waiting.entries()) {
      if (!running.current) {
        stopped = "Stopped.";
        break;
      }
      setMessage({ ok: true, text: `Adding ${index + 1} of ${waiting.length}: ${row.name}` });
      try {
        const { name, email, roll_number, programme, year, department } = row;
        const person = await request<NewPerson>("/admin/people", "POST", {
          name, email, role, roll_number, programme, year, department,
        });
        onAdded(person);
        added++;
        if (!person.email_sent) unsent++;
        ready.push(email);
        const result = person.email_sent
          ? { ok: true, text: "Added, email sent" }
          : { ok: true, text: "Added, but the email was not sent" };
        setResults((old) => ({ ...old, [email]: result }));
      } catch (problem) {
        setResults((old) => ({ ...old, [row.email]: { ok: false, text: explain(problem) } }));
        // A refused person is only their own problem. Anything else would happen to everyone
        if (!(problem instanceof ApiError && [409, 422].includes(problem.status))) {
          stopped = explain(problem);
          break;
        }
        refused++;
      }
    }

    const group = groups.find((g) => String(g.id) === groupId);
    const parts = [`${plural(added, "person").replace("persons", "people")} added.`];
    let ok = !stopped && refused === 0;
    if (refused > 0) parts.push(`${refused} could not be added: see the list.`);
    if (group && ready.length > 0 && running.current) {
      try {
        const answer = await request<Pick<CoursePeopleAdded, "problems">>(
          `/admin/${role === "student" ? "programmes" : "courses"}/${group.id}/people`, "POST", { emails: ready },
        );
        const joined = ready.length - answer.problems.length;
        parts.push(`${joined} of the list ${joined === 1 ? "is" : "are"} in ${group.name} now.`);
        if (answer.problems.length > 0) ok = false;
      } catch (problem) {
        ok = false;
        parts.push(`They could not join ${group.name}: ${explain(problem)}`);
      }
    }
    if (unsent > 0) {
      parts.push(
        `${unsent} did not get their email. Firebase sends about 150 a day, so send it again tomorrow from their details.`,
      );
    }
    if (stopped) parts.push(`${stopped} Import the same list again to carry on.`);
    running.current = false;
    setMessage({ ok, text: parts.join(" ") });
    setBusy(false);
  }

  const toAdd = rows?.filter((row) => stateOf(row).add).length ?? 0;
  const useful = rows?.some((row) => stateOf(row).ok || stateOf(row).add) ?? false;

  return (
    <div className={admin.form}>
      <p className={ui.small}>
        Copy the rows from your spreadsheet, or choose a CSV file. The first line names the columns:
        Name and Email, and if you like Roll number, Programme and Year, or Department for faculty.
        At most {MOST_ROWS} people at a time, because Firebase&apos;s free plan sends about 150 emails
        a day.
      </p>
      <div className={admin.fields}>
        <label className={ui.field}>
          Everyone in the list is
          <select
            value={role}
            disabled={busy}
            onChange={(event) => {
              setRole(event.target.value as typeof role);
              setResults({});
              setGroupId("");
            }}
          >
            <option value="student">a student</option>
            <option value="faculty">faculty</option>
          </select>
        </label>
        <label className={ui.field}>
          {role === "student" ? "Add them to a course (optional)" : "Add them to a subject (optional)"}
          <select value={groupId} disabled={busy} onChange={(event) => setGroupId(event.target.value)}>
            <option value="">{role === "student" ? "No course" : "No subject"}</option>
            {groups.map((group) => (
              <option key={group.id} value={group.id}>
                {group.name}
              </option>
            ))}
          </select>
        </label>
        <label className={ui.field}>
          CSV file
          <input
            type="file"
            accept=".csv,.txt,.tsv,text/csv"
            disabled={busy}
            onChange={(event) => {
              choose(event.target.files?.[0]);
              event.target.value = ""; // the same file can be chosen again
            }}
          />
        </label>
      </div>
      {(programmes.error || subjects.error) && (
        <p role="alert" className={ui.problem}>{programmes.error || subjects.error}</p>
      )}
      <label className={ui.field}>
        Or paste the list here
        <textarea
          rows={6}
          value={text}
          disabled={busy}
          placeholder={EXAMPLE}
          onChange={(event) => {
            setText(event.target.value);
            forget();
          }}
        />
      </label>
      <div className={ui.row}>
        <button type="button" className={ui.button} disabled={busy || !text.trim()} onClick={() => check(text)}>
          Check the list
        </button>
      </div>

      {rows && (
        <>
          <div className={admin.scroll} tabIndex={0} role="region" aria-label="The checked list">
            <table>
              <thead>
                <tr>
                  <th scope="col">Line</th>
                  <th scope="col">Name</th>
                  <th scope="col">Email</th>
                  <th scope="col">Result</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const state = stateOf(row);
                  return (
                    <tr key={row.line}>
                      <td>{row.line}</td>
                      <td>{row.name}</td>
                      <td>{row.email}</td>
                      <td className={state.ok ? undefined : ui.problem}>{state.text}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className={ui.row}>
            <button
              type="button"
              className={ui.primary}
              disabled={busy || !useful || (toAdd === 0 && !groupId)}
              onClick={() => start(rows)}
            >
              {toAdd > 0
                ? `Add ${plural(toAdd, "person").replace("persons", "people")} and email them`
                : `Add them to the ${role === "student" ? "course" : "subject"}`}
            </button>
            {busy && (
              <button type="button" className={ui.button} onClick={() => (running.current = false)}>
                Stop
              </button>
            )}
          </div>
          {busy && <p className={ui.small}>Keep this page open until it has finished.</p>}
        </>
      )}
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </div>
  );
}
