"use client";

import { useState } from "react";
import Picture from "@/components/picture";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Leaderboards } from "@/lib/api";
import { plural } from "@/lib/dates";
import { explain, useSession } from "@/lib/session";
import { useLoad, useNewPicture } from "@/lib/use-load";
import styles from "./leaderboard.module.css";

type Row = Leaderboards["boards"][number]["rows"][number];

const STEPS: Record<number, string> = { 1: styles.first, 2: styles.second, 3: styles.third };

/** The first three, with the winner in the middle. Those who share a place stand equally high. */
function Podium({ rows }: { rows: Row[] }) {
  return (
    <ol className={styles.podium} aria-label="The first three">
      {rows.map((row, index) => (
        <li key={index} className={STEPS[row.place!]}>
          <span aria-hidden="true" className={styles.crown}>
            {row.place === 1 && "👑"}
          </span>
          <span aria-hidden="true" className={styles.face}>
            <Picture avatar={row.avatar} photo={row.photo} />
          </span>
          <span className={styles.who}>
            {row.name}
            {row.me && " (you)"}
          </span>
          <span className={styles.step}>
            <strong>
              <span className={styles.hidden}>Place </span>
              {row.place}
            </strong>
            {plural(row.points, "point")}
          </span>
        </li>
      ))}
    </ol>
  );
}

function Board({ board, joined }: { board: Leaderboards["boards"][number]; joined: boolean }) {
  const { mine } = board;
  const winners = board.rows.filter((row) => row.points > 0 && row.place! <= 3).slice(0, 3);
  const others = board.rows.slice(winners.length);
  return (
    <section className={ui.card} aria-label={board.name}>
      <h2>{board.name}</h2>
      <p className={ui.small}>
        You have {plural(mine.points, "point")}: {mine.quizzes} from class quizzes, {mine.work} from
        assignments, {mine.streak} from your streak.
      </p>
      {joined && winners.length > 0 && <Podium rows={winners} />}
      {joined && others.length > 0 && (
        <ol className={styles.rows}>
          {others.map((row, index) => (
            <li key={index} className={row.me ? styles.me : undefined}>
              <span className={styles.place}>
                <span className={styles.hidden}>Place </span>
                {row.place}
              </span>
              <span aria-hidden="true" className={styles.picture}>
                <Picture avatar={row.avatar} photo={row.photo} />
              </span>
              <span className={styles.name}>
                {row.name}
                {row.me && " (you)"}
              </span>
              <strong>{row.points}</strong>
            </li>
          ))}
        </ol>
      )}
      {joined && board.members === 1 && <p className={ui.small}>Nobody else in this subject has joined yet.</p>}
    </section>
  );
}

export default function Leaderboard() {
  const { request } = useSession();
  const { data, error, reload, update } = useLoad<Leaderboards>("/leaderboards");
  useNewPicture(reload);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function join(joined: boolean) {
    setBusy(true);
    setProblem("");
    try {
      const answer = await request<Leaderboards>("/leaderboards", "PUT", { joined });
      update(() => answer);
    } catch (failed) {
      setProblem(explain(failed));
    }
    setBusy(false);
  }

  return (
    <>
      <h1 className={ui.title}>Leaderboard</h1>
      <p className={ui.lead}>Points for taking part in each of your subjects. Exam and assignment marks do not count.</p>
      <section className={ui.card} aria-label="How to get points">
        <h2>How to get points</h2>
        <ul className={styles.points}>
          <li><strong>10</strong> for each class quiz you take</li>
          <li><strong>2</strong> for each correct answer in it, once the results are released</li>
          <li><strong>10</strong> for each assignment you hand in</li>
          <li><strong>2</strong> for each day of your current streak, up to 20</li>
        </ul>
      </section>
      {data ? (
        <>
          <section className={ui.card} aria-label="Taking part">
            <h2>{data.joined ? "You have joined" : "Join the leaderboard"}</h2>
            <p>
              {data.joined
                ? "Classmates who joined can see your name, picture and points. You can leave at any time."
                : "Classmates who joined will see your name, picture and points in the subjects you share, and you will see theirs. Until you join, only you can see your points."}
            </p>
            <button
              type="button"
              className={data.joined ? ui.button : `${ui.primary} ${styles.join}`}
              disabled={busy}
              onClick={() => join(!data.joined)}
            >
              {busy ? "Saving…" : data.joined ? "Leave" : "Join"}
            </button>
            {problem && (
              <p role="alert" className={ui.problem}>
                {problem}
              </p>
            )}
          </section>
          {data.boards.length === 0 && <p className={ui.card}>You have no subjects yet. Register for a course first.</p>}
          {data.boards.map((board) => (
            <Board key={board.id} board={board} joined={data.joined} />
          ))}
        </>
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading the leaderboard…</p>
      )}
    </>
  );
}
