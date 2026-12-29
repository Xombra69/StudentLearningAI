"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { LibraryFile, MyCourse, QuizResult, Subject, UnfinishedQuiz } from "@/lib/api";
import { dayAndTime, fromUtc, plural } from "@/lib/dates";
import { useLoad } from "@/lib/use-load";
import NewQuiz from "./new-quiz";
import styles from "./quiz.module.css";
import TakeQuiz from "./take-quiz";

const SHOWN = 10;

type Names = Map<number, string>;

/** Official quizzes of the student's courses that are not handed in yet. */
function ClassQuizzes({ courses }: { courses: MyCourse[] }) {
  const waiting = courses.flatMap((course) =>
    (course.quizzes ?? [])
      .filter((quiz) => !quiz.handed_in_at && (quiz.state === "open" || quiz.state === "scheduled"))
      .map((quiz) => ({ ...quiz, course: course.name })),
  );
  if (waiting.length === 0) return null;
  return (
    <section className={ui.card} aria-label="Class quizzes">
      <h2>Class quizzes</h2>
      <p className={ui.small}>From your faculty. You can hand in each one only once.</p>
      <ul className={styles.list}>
        {waiting.map((quiz) => (
          <li key={quiz.id}>
            <div className={styles.what}>
              <strong>{quiz.topic}</strong>
              <p className={ui.small}>
                {quiz.course}
                {quiz.state === "scheduled" && quiz.opens_at && `. Opens ${dayAndTime(quiz.opens_at)}`}
                {quiz.closes_at && `. Closes ${dayAndTime(quiz.closes_at)}`}
              </p>
            </div>
            {quiz.state === "open" && (
              <Link href={`/class-quiz?id=${quiz.id}`} aria-label={`Take the class quiz on ${quiz.topic}`}>
                Take quiz
              </Link>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

function Unfinished({ quizzes, names }: { quizzes: UnfinishedQuiz[]; names: Names }) {
  if (quizzes.length === 0) return null;
  return (
    <section className={ui.card} aria-label="Quizzes to finish">
      <h2>Quizzes to finish</h2>
      <ul className={styles.list}>
        {quizzes.map((quiz) => (
          <li key={quiz.id}>
            <div className={styles.what}>
              <strong>{quiz.topic}</strong>
              <p className={ui.small}>
                {quiz.subject_id !== null &&
                  names.has(quiz.subject_id) &&
                  `${names.get(quiz.subject_id)}. `}
                {plural(quiz.questions, "question")}, made {dayAndTime(quiz.created_at)}
              </p>
            </div>
            <Link href={`/quiz?id=${quiz.id}`} aria-label={`Take the quiz on ${quiz.topic}`}>
              Take quiz
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

function History({ results, names }: { results: QuizResult[]; names: Names }) {
  const [all, setAll] = useState(false);
  return (
    <section className={ui.card} aria-label="Quiz history">
      <h2>Quiz history</h2>
      {results.length === 0 && <p className={ui.small}>You haven&apos;t taken a quiz yet.</p>}
      <ul className={styles.list}>
        {(all ? results : results.slice(0, SHOWN)).map((result, index) => {
          const percent = Math.round((100 * result.score) / result.total);
          return (
            <li key={results.length - index}>
              <div className={styles.what}>
                <strong>{result.topic}</strong>
                <p className={ui.small}>
                  {result.subject_id !== null &&
                    names.has(result.subject_id) &&
                    `${names.get(result.subject_id)}. `}
                  {fromUtc(result.taken_at)}
                </p>
              </div>
              <label className={styles.score}>
                {result.score} / {result.total} ({percent}%)
                <progress value={result.score} max={result.total} />
              </label>
            </li>
          );
        })}
      </ul>
      {results.length > SHOWN && (
        <button type="button" onClick={() => setAll(!all)} className={ui.button}>
          {all ? "Show fewer" : `Show all ${results.length}`}
        </button>
      )}
    </section>
  );
}

function Overview({ topic, subjectId }: { topic: string; subjectId: number | null }) {
  const subjects = useLoad<Subject[]>("/subjects");
  const unfinished = useLoad<UnfinishedQuiz[]>("/quizzes/unfinished");
  const history = useLoad<QuizResult[]>("/quizzes/history");
  const files = useLoad<LibraryFile[]>("/files");
  const courses = useLoad<MyCourse[]>("/my-courses");
  const names: Names = new Map(subjects.data?.map((subject) => [subject.id, subject.name]));
  const error = subjects.error || unfinished.error || history.error || files.error || courses.error;

  function reload() {
    subjects.reload();
    unfinished.reload();
    history.reload();
    files.reload();
    courses.reload();
  }

  return (
    <>
      <h1 className={ui.title}>Quiz</h1>
      <p className={ui.lead}>
        Practice questions are written only from your <Link href="/library">library</Link>, and ones you
        have already had on a topic are not repeated.
      </p>
      {subjects.data && unfinished.data && history.data && files.data && courses.data ? (
        <>
          <ClassQuizzes courses={courses.data} />
          <NewQuiz
            key={`${subjectId}/${topic}`}
            subjects={subjects.data}
            topic={topic}
            subjectId={files.data.some((file) => file.subject_id === subjectId) ? subjectId : null}
          />
          <Unfinished quizzes={unfinished.data} names={names} />
          <History results={history.data} names={names} />
        </>
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading your quizzes…</p>
      )}
    </>
  );
}

export default function Quizzes() {
  const query = useSearchParams();
  const id = query.get("id");
  if (id) return <TakeQuiz key={id} id={id} />;
  return (
    <Overview topic={query.get("topic") ?? ""} subjectId={Number(query.get("subject")) || null} />
  );
}
