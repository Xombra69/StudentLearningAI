"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, type Job } from "./api";
import { CHANGED, explain, useSession } from "./session";

const MAX_LOST = 10; // failed checks in a row before giving up
const ASKED = "asked"; // stored until the backend has given the job a number

/** Starts slow work on the backend and follows it until it is finished.
 * Only the job's number is remembered in this tab, so refreshing the page does not lose it. */
export function useJob<Result>(kind: string, about = "") {
  const { account, request } = useSession();
  const key = `job:${account.id}:${kind}:${about}`;
  const [id, setId] = useState(() => sessionStorage.getItem(key));
  const [job, setJob] = useState<Job<Result> | null>(null);
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);

  const clear = useCallback(() => {
    sessionStorage.removeItem(key);
    setId(null);
    setJob(null);
    setError("");
  }, [key]);

  /** Keep showing the result now, but not after a refresh. */
  const forget = useCallback(() => sessionStorage.removeItem(key), [key]);

  /** Returns whether the backend accepted the job. */
  const start = useCallback(
    async (path: string, body?: unknown, method = "POST") => {
      clear();
      setStarting(true);
      sessionStorage.setItem(key, ASKED);
      try {
        const created = await request<Job<Result>>(path, method, body);
        sessionStorage.setItem(key, created.id);
        setJob(created);
        setId(created.id);
        setStarting(false);
        return true;
      } catch (problem) {
        // Without an answer (also when the page is being refreshed) the job may have started
        const refused = problem instanceof ApiError && problem.status > 0;
        if (refused) sessionStorage.removeItem(key);
        setError(explain(problem));
      }
      setStarting(false);
      return false;
    },
    [clear, key, request],
  );

  useEffect(() => {
    if (!id) return;
    let stopped = false;
    let lost = 0;
    let checks = 0;
    let timer: ReturnType<typeof setTimeout>;
    const check = async () => {
      try {
        if (id === ASKED) {
          // The page was refreshed before the number arrived
          const current = await request<Job<Result> | null>("/jobs/current");
          if (stopped) return;
          if (current?.kind === kind) {
            sessionStorage.setItem(key, current.id);
            setId(current.id);
          } else {
            clear();
          }
          return;
        }
        const latest = await request<Job<Result>>(`/jobs/${id}`);
        if (stopped) return;
        lost = 0;
        setJob(latest);
        if (latest.status === "finished") {
          window.dispatchEvent(new Event(CHANGED));
          return;
        }
        if (latest.status === "failed") {
          sessionStorage.removeItem(key);
          setError(latest.error ?? "This could not be finished. Try again.");
          return;
        }
      } catch (problem) {
        if (stopped) return;
        const status = problem instanceof ApiError ? problem.status : 0;
        if (status === 404) {
          clear(); // too old: the backend no longer has it
          return;
        }
        if (++lost >= MAX_LOST) {
          setError(explain(problem));
          return;
        }
      }
      timer = setTimeout(check, ++checks < 20 ? 1500 : 4000);
    };
    timer = setTimeout(check, 300);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [clear, id, key, kind, request]);

  const working = !error && (starting || (id !== null && job?.status !== "finished"));
  return {
    start,
    clear,
    forget,
    working,
    starting,
    step: job?.step ?? null,
    steps: job?.steps ?? null,
    error,
    waiting: job?.status === "waiting",
    result: !error && job?.status === "finished" ? job.result : null,
  };
}
