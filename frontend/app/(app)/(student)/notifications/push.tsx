"use client";

import { useEffect, useState } from "react";
import ui from "@/components/ui.module.css";
import { ApiError } from "@/lib/api";
import { pushState, sendTest, turnOff, turnOn, type PushState } from "@/lib/push";
import { useSession } from "@/lib/session";

const EXPLAIN: Partial<Record<PushState, string>> = {
  blocked:
    "This browser blocks messages from Study Assistant. Allow notifications for this site in the browser's settings, then open this page again.",
  unsupported: "This browser cannot show messages. The list on this page always works.",
  "needs-home-screen":
    "On an iPhone or iPad, first add Study Assistant to your home screen: press Share, then Add to Home Screen. Open it from there and come back to this page.",
};

export default function Push() {
  const { account, request } = useSession();
  const [state, setState] = useState<PushState | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  useEffect(() => {
    let left = false;
    pushState(account.id).then(
      (found) => left || setState(found),
      () => left || setState("unsupported"),
    );
    return () => {
      left = true;
    };
  }, [account.id]);

  async function run(work: () => Promise<string>) {
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      setMessage({ ok: true, text: await work() });
    } catch (problem) {
      const text =
        problem instanceof ApiError
          ? problem.message
          : "This browser could not be registered for messages. Try again later.";
      setMessage({ ok: false, text });
    }
    setBusy(false);
  }

  return (
    <section className={ui.card} aria-label="Messages on this device">
      <h2>Messages on this device</h2>
      <p className={ui.small}>
        Get a message for new work and results, before a study session, and the evening before an
        exam or deadline, also when this site is closed. Messages never contain marks.
      </p>
      {state === null ? (
        <p role="status">Checking this browser…</p>
      ) : EXPLAIN[state] ? (
        <p>{EXPLAIN[state]}</p>
      ) : state === "off" ? (
        <button
          type="button"
          className={ui.primary}
          disabled={busy}
          onClick={() =>
            run(async () => {
              const next = await turnOn(account.id, request);
              setState(next);
              return next === "on" ? "Messages are on. Send a test to see one." : "";
            })
          }
        >
          {busy ? "Turning on…" : "Turn on messages"}
        </button>
      ) : (
        <div className={ui.row}>
          <button
            type="button"
            className={ui.button}
            disabled={busy}
            onClick={() =>
              run(async () => {
                await sendTest(request);
                return "Sent. It should appear within a few seconds.";
              })
            }
          >
            Send a test
          </button>
          <button
            type="button"
            className={ui.button}
            disabled={busy}
            onClick={() =>
              run(async () => {
                await turnOff(request);
                setState("off");
                return "Messages are off on this device.";
              })
            }
          >
            Turn off messages
          </button>
        </div>
      )}
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </section>
  );
}
