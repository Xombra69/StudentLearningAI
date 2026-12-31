"use client";

import { useEffect, useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import ui from "@/components/ui.module.css";
import type { TaughtQuiz } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import styles from "./teaching.module.css";

const OPTIONS = 4;
const MOST_QUESTIONS = 50;

type Question = { question: string; options: string[]; right: number | null; explanation: string };
type Draft = { topic: string; questions: Question[] };

const EMPTY: Question = { question: "", options: Array(OPTIONS).fill(""), right: null, explanation: "" };

function toDraft(quiz: TaughtQuiz): Draft {
  return {
    topic: quiz.topic,
    questions: quiz.questions.map((q) => ({
      question: q.question,
      options: [...q.options, ...Array(Math.max(0, OPTIONS - q.options.length)).fill("")],
      right: q.options.indexOf(q.answer),
      explanation: q.explanation,
    })),
  };
}

/** The first thing that is missing, or nothing. */
function problemWith(draft: Draft) {
  if (!draft.topic.trim()) return "Enter a topic.";
  for (const [index, q] of draft.questions.entries()) {
    const name = `Question ${index + 1}`;
    const filled = q.options.map((o) => o.trim()).filter(Boolean);
    if (!q.question.trim()) return `${name} has no text.`;
    if (filled.length < 2) return `${name} needs at least two options.`;
    if (new Set(filled).size < filled.length) return `${name} has the same option twice.`;
    if (q.right === null || !q.options[q.right]?.trim()) return `Choose the correct option of question ${index + 1}.`;
  }
  return "";
}

type Props = { quiz: TaughtQuiz; onSaved: (quiz: TaughtQuiz) => void; onDirty: (dirty: boolean) => void };

/** The questions of a draft. */
export default function QuizEditor({ quiz, onSaved, onDirty }: Props) {
  const { request } = useSession();
  const [draft, setDraft] = useState(() => toDraft(quiz));
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  // The browser asks before a refresh or closing the tab throws the changes away
  useEffect(() => {
    if (!dirty) return;
    const ask = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [dirty]);

  function mark(value: boolean) {
    setDirty(value);
    onDirty(value);
  }

  function change(next: Draft) {
    setDraft(next);
    setMessage({ ok: true, text: "" });
    mark(true);
  }

  function edit(index: number, part: Partial<Question>) {
    change({ ...draft, questions: draft.questions.map((q, i) => (i === index ? { ...q, ...part } : q)) });
  }

  async function save(event: SyntheticEvent) {
    event.preventDefault();
    const problem = problemWith(draft);
    if (problem) return setMessage({ ok: false, text: problem });
    setBusy(true);
    try {
      const saved = await request<TaughtQuiz>(`/teaching/quizzes/${quiz.id}`, "PUT", {
        topic: draft.topic.trim(),
        questions: draft.questions.map((q) => ({
          question: q.question.trim(),
          options: q.options.map((o) => o.trim()).filter(Boolean),
          answer: q.options[q.right!].trim(),
          explanation: q.explanation.trim(),
        })),
      });
      setDraft(toDraft(saved));
      mark(false);
      setMessage({ ok: true, text: "Saved. Students see it after you publish it below." });
      onSaved(saved);
    } catch (failure) {
      setMessage({ ok: false, text: explain(failure) });
    }
    setBusy(false);
  }

  return (
    <form onSubmit={save} className={admin.form}>
      <label className={ui.field}>
        Topic
        <input
          value={draft.topic}
          maxLength={200}
          disabled={busy}
          autoComplete="off"
          onChange={(event) => change({ ...draft, topic: event.target.value })}
        />
      </label>
      {draft.questions.map((q, index) => (
        <fieldset key={index} disabled={busy} className={styles.question}>
          <legend>Question {index + 1}</legend>
          <label className={ui.field}>
            Question
            <textarea
              rows={2}
              value={q.question}
              maxLength={1000}
              onChange={(event) => edit(index, { question: event.target.value })}
            />
          </label>
          <p className={ui.small}>Options. Select the button next to the correct one.</p>
          {q.options.map((option, n) => (
            <div key={n} className={styles.option}>
              <input
                type="radio"
                name={`right-${quiz.id}-${index}`}
                checked={q.right === n}
                aria-label={`Option ${n + 1} of question ${index + 1} is correct`}
                onChange={() => edit(index, { right: n })}
              />
              <input
                value={option}
                maxLength={500}
                autoComplete="off"
                aria-label={`Option ${n + 1} of question ${index + 1}`}
                onChange={(event) =>
                  edit(index, { options: q.options.map((o, i) => (i === n ? event.target.value : o)) })
                }
              />
            </div>
          ))}
          <label className={ui.field}>
            Explanation, shown with the results (optional)
            <textarea
              rows={2}
              value={q.explanation}
              maxLength={1000}
              onChange={(event) => edit(index, { explanation: event.target.value })}
            />
          </label>
          <div>
            <button
              type="button"
              className={ui.button}
              onClick={() => change({ ...draft, questions: draft.questions.filter((_, i) => i !== index) })}
            >
              Remove question {index + 1}
            </button>
          </div>
        </fieldset>
      ))}
      <div className={ui.row}>
        <button
          type="button"
          className={ui.button}
          disabled={busy || draft.questions.length >= MOST_QUESTIONS}
          onClick={() => change({ ...draft, questions: [...draft.questions, EMPTY] })}
        >
          Add a question
        </button>
        <button type="submit" className={ui.primary} disabled={busy || !dirty}>
          {busy ? "Saving…" : dirty ? `Save ${plural(draft.questions.length, "question")}` : "Nothing to save"}
        </button>
      </div>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </form>
  );
}
