"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode, type SyntheticEvent } from "react";
import Confirm from "@/components/confirm";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Quiz } from "@/lib/api";
import { plural } from "@/lib/dates";
import { quizLink } from "@/lib/links";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import styles from "./quiz.module.css";

type Answers = (string | null)[];

/** Answers chosen so far, kept in this tab so that a refresh does not lose them. */
function readDraft(key: string, quiz: Pick<Quiz, "questions">): Answers {
  let saved: unknown = null;
  try {
    saved = JSON.parse(sessionStorage.getItem(key) ?? "null");
  } catch {
    // Not readable: start empty
  }
  return quiz.questions.map((question, index) => {
    const answer = Array.isArray(saved) ? saved[index] : null;
    return question.options.includes(answer) ? answer : null;
  });
}

type QuestionsProps<Kind> = {
  quiz: Kind;
  path: string;
  onDone: (quiz: Kind) => void;
  onProblem: () => void;
};

/** The questions of a practice or class quiz. `path` is its address on the backend. */
export function Questions<Kind extends Pick<Quiz, "id" | "questions">>({
  quiz,
  path,
  onDone,
  onProblem,
}: QuestionsProps<Kind>) {
  const { account, request } = useSession();
  const key = `quiz:${account.id}:${quiz.id}`;
  const [answers, setAnswers] = useState(() => readDraft(key, quiz));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const total = quiz.questions.length;
  const missing = answers.flatMap((answer, index) => (answer === null ? [index + 1] : []));

  function choose(index: number, option: string) {
    const next = answers.map((answer, i) => (i === index ? option : answer));
    setAnswers(next);
    sessionStorage.setItem(key, JSON.stringify(next));
  }

  async function submit() {
    setBusy(true);
    setError("");
    try {
      const marked = await request<Kind>(`${path}/submit`, "POST", { answers });
      sessionStorage.removeItem(key);
      onDone(marked);
    } catch (problem) {
      setError(explain(problem));
      setBusy(false);
      onProblem(); // the answers may have arrived although we got no reply
    }
  }

  return (
    <form
      onSubmit={(event: SyntheticEvent) => {
        event.preventDefault();
        if (missing.length === 0) submit();
      }}
    >
      {quiz.questions.map((question, index) => (
        <fieldset key={index} disabled={busy} className={`${ui.card} ${styles.question}`}>
          <legend>
            {index + 1}. {question.question}
          </legend>
          {question.options.map((option) => (
            <label key={option}>
              <input
                type="radio"
                name={`question-${index}`}
                checked={answers[index] === option}
                onChange={() => choose(index, option)}
              />
              <span>{option}</span>
            </label>
          ))}
        </fieldset>
      ))}
      <div className={styles.submit}>
        <p role="status">
          {total - missing.length} of {total} answered
        </p>
        {missing.length === 0 ? (
          <button type="submit" disabled={busy} className={ui.primary}>
            {busy ? "Checking…" : "Submit answers"}
          </button>
        ) : (
          <Confirm
            label="Submit answers"
            question={`Not answered: question ${missing.join(", ")}. These count as wrong, and you can submit only once.`}
            yes="Submit anyway"
            busy={busy}
            onYes={submit}
          />
        )}
        <p role="alert" className={ui.problem}>
          {error}
        </p>
      </div>
    </form>
  );
}

type ReviewProps = { review: NonNullable<Quiz["review"]>; focus?: boolean; children: ReactNode };

/** The score, with links below it, and every question with its answer. */
export function Review({ review, focus = false, children }: ReviewProps) {
  const heading = useRef<HTMLHeadingElement>(null);

  // After submitting, start at the score instead of the bottom of the page
  useEffect(() => {
    if (focus) heading.current?.focus();
  }, [focus]);

  return (
    <>
      <section className={ui.card} aria-label="Your score">
        <h2 ref={heading} tabIndex={-1}>
          {review.score} / {review.total} ({review.percent}%)
        </h2>
        <p>{review.verdict}</p>
        <p className={styles.links}>{children}</p>
      </section>
      {review.questions.map((question, index) => (
        <details key={index} open={!question.correct} className={`${ui.card} ${styles.answer}`}>
          <summary>
            <span className={`${ui.badge} ${question.correct ? ui.good : ui.bad}`}>
              {question.correct ? "Correct" : "Wrong"}
            </span>{" "}
            {index + 1}. {question.question}
          </summary>
          {!question.correct && <p>Your answer: {question.given ?? "Not answered"}</p>}
          <p>
            <strong>Correct answer:</strong> {question.answer}
          </p>
          <p className={ui.small}>{question.explanation}</p>
        </details>
      ))}
    </>
  );
}

export default function TakeQuiz({ id }: { id: string }) {
  const path = `/quizzes/${encodeURIComponent(id)}`;
  const { data, error, reload, update } = useLoad<Quiz>(path);
  const [justDone, setJustDone] = useState(false);

  if (!data) {
    return (
      <>
        <h1 className={ui.title}>Quiz</h1>
        {error ? (
          <>
            <Problem text={error} onRetry={reload} />
            <p className={styles.links}>
              <Link href="/quiz" className={styles.back}>
                All quizzes
              </Link>
            </p>
          </>
        ) : (
          <p role="status">Loading your quiz…</p>
        )}
      </>
    );
  }
  return (
    <>
      <h1 className={ui.title}>{data.topic}</h1>
      {data.review ? (
        <Review review={data.review} focus={justDone}>
          <Link href={quizLink(data.topic, data.subject_id)}>New quiz on this topic</Link>
          <Link href="/quiz">All quizzes</Link>
        </Review>
      ) : (
        <>
          {data.questions.length < data.asked && (
            <p className={ui.small}>
              Only {plural(data.questions.length, "new question")} could be made from your notes on this
              topic. Add more material to your <Link href="/library">library</Link> for more.
            </p>
          )}
          <Questions
            quiz={data}
            path={path}
            onDone={(marked) => {
              setJustDone(true);
              update(() => marked);
            }}
            onProblem={reload}
          />
        </>
      )}
    </>
  );
}
