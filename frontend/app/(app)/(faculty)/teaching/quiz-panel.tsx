"use client";

import { useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import Section from "@/components/section";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { TaughtQuiz } from "@/lib/api";
import { dayAndTime, plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import QuizEditor from "./quiz-editor";
import styles from "./teaching.module.css";

function Questions({ quiz, handedIn }: { quiz: TaughtQuiz; handedIn: number }) {
  return (
    <ol className={styles.questions}>
      {quiz.questions.map((q, index) => (
        <li key={index}>
          {q.question}
          <ul>
            {q.options.map((option) => (
              <li key={option}>
                {option}
                {option === q.answer && <strong> (correct)</strong>}
              </li>
            ))}
          </ul>
          {q.explanation && <p className={ui.small}>{q.explanation}</p>}
          {handedIn > 0 && (
            <p className={ui.small}>
              {q.right} of {handedIn} answered correctly
            </p>
          )}
        </li>
      ))}
    </ol>
  );
}

function Scores({ quiz }: { quiz: TaughtQuiz }) {
  if (quiz.students.length === 0) {
    return <p>This course has no students yet. An administrator adds them.</p>;
  }
  return (
    <ul className={admin.list} aria-label={`Scores of ${quiz.topic}`}>
      {quiz.students.map((student) => (
        <li key={student.id} className={admin.line}>
          <span className={admin.who}>
            {student.name}
            <small>
              {[student.roll_number, student.handed_in_at && `handed in ${dayAndTime(student.handed_in_at)}`]
                .filter(Boolean)
                .join(" · ")}
            </small>
          </span>
          {student.handed_in_at ? (
            <strong>
              {student.score} / {quiz.questions.length}
            </strong>
          ) : (
            <span className={ui.badge}>Not handed in</span>
          )}
        </li>
      ))}
    </ul>
  );
}

type Send = (action: string, body?: object, done?: string) => Promise<void>;
type TimesProps = { quiz: TaughtQuiz; busy: boolean; blocked: boolean; send: Send };

/** Publishes a quiz, or changes the times of one that is open. */
function TimesForm({ quiz, busy, blocked, send }: TimesProps) {
  const draft = quiz.state === "draft";
  const label = draft ? "Publish quiz" : quiz.state === "closed" ? "Open again" : "Save times";

  function open(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    send(
      "open",
      { opens_at: data.get("opens") || null, closes_at: data.get("closes") || null },
      draft ? "Published. Students find it on their Quiz page." : "Saved.",
    );
  }

  return (
    <form onSubmit={open} className={admin.form}>
      <div className={admin.fields}>
        <label className={ui.field}>
          Opens at (India time, empty = now)
          <input
            name="opens"
            type="datetime-local"
            defaultValue={quiz.state === "scheduled" ? quiz.opens_at?.slice(0, 16) : ""}
          />
        </label>
        <label className={ui.field}>
          Closes at (empty = you close it)
          <input
            name="closes"
            type="datetime-local"
            defaultValue={quiz.state === "closed" ? "" : quiz.closes_at?.slice(0, 16)}
          />
        </label>
      </div>
      {draft && (
        <label className={styles.check}>
          <input type="checkbox" required />
          <span>I have checked every question and its correct answer.</span>
        </label>
      )}
      {blocked && <p className={ui.small}>Save your changes to the questions first.</p>}
      <div className={ui.row}>
        <button type="submit" className={draft ? ui.primary : ui.button} disabled={busy || blocked}>
          {label}
        </button>
      </div>
    </form>
  );
}

/** Everything about one class quiz. What is possible depends on how far it is. */
export default function QuizPanel({ id, onChange }: { id: string; onChange: () => void }) {
  const { request } = useSession();
  const path = `/teaching/quizzes/${id}`;
  const { data: quiz, error, reload, update } = useLoad<TaughtQuiz>(path);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  if (!quiz) {
    return error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading the quiz…</p>;
  }

  async function run(work: () => Promise<void>, done: string) {
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      await work();
      setMessage({ ok: true, text: done });
      onChange();
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  const send: Send = (action, body, done = "Done.") =>
    run(async () => {
      const changed = await request<TaughtQuiz>(`${path}/${action}`, "POST", body);
      update(() => changed);
    }, done);

  const { state } = quiz;
  const handedIn = quiz.students.filter((s) => s.handed_in_at).length;
  const running = state === "open" || state === "scheduled";

  return (
    <div className={admin.edit}>
      {state === "draft" ? (
        <>
          <p>
            Students cannot see this quiz yet. Check the questions, then{" "}
            <a href={`#publish-${id}`}>publish it</a> at the end.
          </p>
          <QuizEditor
            quiz={quiz}
            onDirty={setDirty}
            onSaved={(saved) => {
              update(() => saved);
              onChange();
            }}
          />
        </>
      ) : (
        <>
          <p>
            {handedIn} of {plural(quiz.students.length, "student")} handed in.
          </p>
          <Section title="Scores">
            <Scores quiz={quiz} />
          </Section>
          <Section title={`Questions (${quiz.questions.length})`}>
            <Questions quiz={quiz} handedIn={handedIn} />
          </Section>
        </>
      )}

      {state === "draft" && (
        <section id={`publish-${id}`} className={styles.publish} aria-label={`Publish ${quiz.topic}`}>
          <h4>Publish this quiz</h4>
          {quiz.questions.length > 0 ? (
            <TimesForm quiz={quiz} busy={busy} blocked={dirty} send={send} />
          ) : (
            <p>Add at least one question and save it. Then you can publish the quiz here.</p>
          )}
        </section>
      )}
      {(running || state === "closed") && (
        <Section title={running ? "Change the times" : "Open this quiz again"}>
          <TimesForm key={state} quiz={quiz} busy={busy} blocked={false} send={send} />
        </Section>
      )}

      <div className={ui.row}>
        {running && (
          <Confirm
            label="Close quiz"
            question="Close this quiz now? Students who are still answering cannot hand in any more."
            yes="Close"
            busy={busy}
            onYes={() => send("close", undefined, "Closed. You can release the results now.")}
          />
        )}
        {state === "closed" && (
          <Confirm
            label="Release results"
            question="Release the results? Each student who handed in sees their own score, all questions and the correct answers."
            yes="Release"
            busy={busy}
            onYes={() => send("publish", { published: true }, "Students can see their results now.")}
          />
        )}
        {state === "released" && (
          <Confirm
            label="Hide results"
            question="Hide the results from the students again? They may already have seen the answers. Nothing is deleted."
            yes="Hide"
            busy={busy}
            onYes={() => send("publish", { published: false }, "Hidden from students again.")}
          />
        )}
        {state !== "draft" && handedIn === 0 && (
          <Confirm
            label="Back to draft"
            question="Take this quiz back to change its questions? Students no longer see it."
            yes="Take back"
            busy={busy}
            onYes={() => send("draft", undefined, "This is a draft again.")}
          />
        )}
        {handedIn === 0 && (
          <Confirm
            label="Delete quiz"
            question={`Delete ${quiz.topic} and its questions? This cannot be undone.`}
            yes="Delete"
            busy={busy}
            onYes={() => run(() => request(path, "DELETE"), "Deleted.")}
          />
        )}
      </div>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </div>
  );
}
