"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { explain, useSession } from "./session";

/** Loads something from the backend, and again each time the page is opened.
 * The last answer stays visible while a new one is on its way. */
export function useLoad<T>(path: string, refreshSeconds = 0) {
  const { request } = useSession();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const turn = useRef(0);

  const reload = useCallback(async () => {
    const mine = ++turn.current;
    try {
      const answer = await request<T>(path);
      if (mine !== turn.current) return;
      setData(answer);
      setError("");
    } catch (problem) {
      if (mine === turn.current) setError(explain(problem));
    }
  }, [path, request]);

  useEffect(() => {
    const first = setTimeout(reload);
    const timer = refreshSeconds
      ? setInterval(() => {
          if (document.visibilityState === "visible") reload();
        }, refreshSeconds * 1000)
      : undefined;
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [reload, refreshSeconds]);

  /** Show a change that the backend has confirmed. */
  const update = useCallback((change: (old: T) => T) => {
    turn.current++; // an answer from before the change would undo it
    setData((old) => (old === null ? old : change(old)));
  }, []);

  return { data, error, reload, update };
}
