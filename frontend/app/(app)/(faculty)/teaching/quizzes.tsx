"use client";

import { useCallback, useEffect, useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import Section from "@/components/section";
import ui from "@/components/ui.module.css";
import type { TaughtCourse, TaughtQuiz, TaughtQuizSummary } from "@/lib/api";
import { dayAndTime, plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useJob } from "@/lib/use-job";
import QuizPanel from "./quiz-panel";

const SIZES = [5, 10, 15];
const TYPES = ".pdf,.docx,.txt,.md";
const MOST_BYTES = 10 * 1024 * 1024;
const STATES = {
  draft: "Draft, not published",
  scheduled: "Not open yet",
  open: "Open",
  closed: "Closed",
  released: "Results released",
};

type Props = { course: TaughtCourse; onChange: () => void };

function NewQuiz({ course, onMade }: { course: TaughtCourse; onMade: (id: string) => void }) {
  const { request } = useSession();
  const job = useJob<{ quiz_id: string }>("class-quiz", String(course.id));
  const [withAi, setWithAi] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });
  const { forget, result } = job;

  useEffect(() => {
    if (!result) return;
    forget();
    onMade(result.quiz_id);
  }, [forget, onMade, result]);

  async function make(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const topic = String(data.get("topic")).trim();
    setMessage({ ok: true, text: "" });
    if (!topic) return setMessage({ ok: false, text: "Enter a topic first." });
    if (withAi) {
      const file = data.get("file");
      const chosen = file instanceof File && file.name ? file : null;
      const text = String(data.get("text")).trim();
      if (!chosen && !text) return setMessage({ ok: false, text: "Choose a file or paste some text." });
      if (chosen && chosen.size > MOST_BYTES) {
        return setMessage({ ok: false, text: "The file is larger than 10 MB." });
      }
      const upload = new FormData();
      upload.append("topic", topic);
      upload.append("count", String(data.get("count")));
      if (chosen) upload.append("file", chosen);
      else upload.append("text", text);
      if (await job.start(`/teaching/courses/${course.id}/quizzes/generate`, upload)) form.reset();
      return;
    }
    job.clear();
    setBusy(true);
    try {
      const made = await request<TaughtQuiz>(`/teaching/courses/${course.id}/quizzes`, "POST", { topic });
      form.reset();
      setMessage({ ok: true, text: "Added as a draft. It is open in the list above, ready for your questions." });
      onMade(made.id);
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return (
    <form onSubmit={make} className={admin.form}>
      <label className={ui.field}>
        Topic
        <input name="topic" required maxLength={200} autoComplete="off" />
      </label>
      <fieldset className={ui.chips}>
        <legend>Who writes the questions?</legend>
        <label>
          <input type="radio" name="way" checked={withAi} onChange={() => setWithAi(true)} />
          AI, from my material
        </label>
        <label>
          <input type="radio" name="way" checked={!withAi} onChange={() => setWithAi(false)} />
          I write them myself
        </label>
      </fieldset>
      {withAi && (
        <>
          <fieldset className={ui.chips}>
            <legend>Number of questions</legend>
            {SIZES.map((size) => (
              <label key={size}>
                <input type="radio" name="count" value={size} defaultChecked={size === SIZES[0]} />
                {size}
              </label>
            ))}
          </fieldset>
          <label className={ui.field}>
            File
            <input name="file" type="file" accept={TYPES} />
            <span className={ui.small}>PDF, Word (.docx), text or Markdown, up to 10 MB.</span>
          </label>
          <label className={ui.field}>
            Or paste text (used only without a file)
            <textarea name="text" rows={5} maxLength={300_000} />
          </label>
          <p className={ui.small}>
            The material is sent to Google&apos;s AI and not kept here. Leave out names and marks of
            students. AI makes mistakes: the quiz stays a draft until you have checked it.
          </p>
        </>
      )}
      <div className={ui.row}>
        <button type="submit" className={ui.primary} disabled={busy || job.working}>
          {job.working ? "Writing questions…" : withAi ? "Write a draft" : "Add an empty draft"}
        </button>
      </div>
      <p role="status" className={message.ok && !job.working ? ui.success : ui.small}>
        {job.working
          ? "This can take a minute or two. You can use the rest of the page meanwhile."
          : result
            ? "Your draft is open in the list above. Check every question before you publish it."
            : message.ok && message.text}
      </p>
      <p role="alert" className={ui.problem}>
        {message.ok ? job.error : message.text}
      </p>
    </form>
  );
}

function about(quiz: TaughtQuizSummary) {
  const parts = [plural(quiz.questions, "question")];
  if (quiz.state === "scheduled" && quiz.opens_at) parts.push(`opens ${dayAndTime(quiz.opens_at)}`);
  if ((quiz.state === "open" || quiz.state === "scheduled") && quiz.closes_at) {
    parts.push(`closes ${dayAndTime(quiz.closes_at)}`);
  }
  return parts.join(" · ");
}

export default function Quizzes({ course, onChange }: Props) {
  const [newest, setNewest] = useState("");
  const made = useCallback(
    (id: string) => {
      setNewest(id); // first, so that it appears in the list already open
      onChange();
    },
    [onChange],
  );

  return (
    <>
      <p className={ui.small}>
        Students see a quiz after you publish it, and hand it in once. They see their score and the
        correct answers only after you close it and release the results. Class quizzes do not count for
        the support list.
      </p>
      <ul className={admin.list}>
        {course.quizzes?.map((quiz) => (
          <li key={quiz.id}>
            <div className={admin.line}>
              <span className={admin.who}>
                {quiz.topic}
                <small>{about(quiz)}</small>
              </span>
              <span className={`${ui.badge} ${quiz.state === "released" ? ui.good : ""}`}>
                {STATES[quiz.state]}
                {quiz.state !== "draft" && ` · ${quiz.handed_in} of ${course.students} handed in`}
              </span>
            </div>
            <Section
              keep={quiz.state === "draft"}
              start={quiz.id === newest}
              title={quiz.state === "draft" ? `Edit and publish ${quiz.topic}` : `Manage ${quiz.topic}`}
            >
              <QuizPanel id={quiz.id} onChange={onChange} />
            </Section>
          </li>
        ))}
      </ul>
      <h3 className={admin.part}>New class quiz</h3>
      <NewQuiz course={course} onMade={made} />
    </>
  );
}
