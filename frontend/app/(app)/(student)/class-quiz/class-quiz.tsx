"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { ClassQuiz as Quiz } from "@/lib/api";
import { dayAndTime } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";
import styles from "../quiz/quiz.module.css";
import { Questions, Review } from "../quiz/take-quiz";

/** Why there is nothing to answer now. */
function status(quiz: Quiz) {
  if (quiz.handed_in_at) {
    return `You handed this quiz in on ${dayAndTime(quiz.handed_in_at)}. You will see your score and the correct answers here when your faculty releases the results.`;
  }
  if (quiz.state === "scheduled" && quiz.opens_at) {
    return `This quiz opens on ${dayAndTime(quiz.opens_at)}. Come back then.`;
  }
  return "This quiz is closed, and you did not hand it in. Ask your faculty if you think this is wrong.";
}

function OneQuiz({ id }: { id: string }) {
  const path = `/class-quizzes/${encodeURIComponent(id)}`;
  const { data: quiz, error, reload, update } = useLoad<Quiz>(path);
  if (!quiz) {
    return (
      <>
        <h1 className={ui.title}>Class quiz</h1>
        {error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading your quiz…</p>}
      </>
    );
  }
  return (
    <>
      <h1 className={ui.title}>{quiz.topic}</h1>
      <p className={ui.lead}>Class quiz in {quiz.course}</p>
      {quiz.review ? (
        <Review review={quiz.review}>
          <Link href="/marks">All marks</Link>
        </Review>
      ) : quiz.questions.length > 0 ? (
        <>
          <p>
            You can hand in only once, and your faculty sees your score.
            {quiz.closes_at && ` Hand in before ${dayAndTime(quiz.closes_at)}: answers are not sent by themselves.`}
          </p>
          <Questions quiz={quiz} path={path} onDone={(done) => update(() => done)} onProblem={reload} />
        </>
      ) : (
        <section className={ui.card} aria-label="Status">
          <p role="status">{status(quiz)}</p>
          <p className={styles.links}>
            <Link href="/quiz">All quizzes</Link>
            <Link href="/marks">All marks</Link>
          </p>
        </section>
      )}
    </>
  );
}

export default function ClassQuiz() {
  const id = useSearchParams().get("id") ?? "";
  return <OneQuiz key={id} id={id || "none"} />;
}
