"use client";

import { useState, type SyntheticEvent } from "react";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Profile as Me } from "@/lib/api";
import { AVATARS, PROFILE_CHANGED } from "@/lib/avatars";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";
import styles from "./profile.module.css";

const LEAST = 25;
const MOST = 240;

function ProfileForm({ me, onSaved }: { me: Me; onSaved: (me: Me) => void }) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function save(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      onSaved(
        await request<Me>("/me", "PATCH", {
          avatar: data.get("avatar"),
          daily_limit: Number(data.get("limit")),
        }),
      );
      window.dispatchEvent(new Event(PROFILE_CHANGED));
      setMessage({ ok: true, text: "Saved." });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  return (
    <form onSubmit={save} className={`${ui.card} ${styles.form}`}>
      <fieldset className={styles.avatars}>
        <legend>Picture</legend>
        {Object.entries(AVATARS).map(([id, avatar]) => (
          <label key={id}>
            <input type="radio" name="avatar" value={id} defaultChecked={me.avatar === id} />
            <span aria-hidden="true">{avatar.picture}</span>
            {avatar.name}
          </label>
        ))}
      </fieldset>
      <label className={ui.field}>
        Daily study limit, in minutes
        <input
          name="limit"
          type="number"
          min={LEAST}
          max={MOST}
          required
          defaultValue={Math.min(MOST, Math.max(LEAST, me.daily_limit))}
        />
        <span className={ui.small}>
          Between {LEAST} and {MOST}. Your schedule stays inside it, and you get a reminder to take
          a break when you reach it. It never stops you from studying.
        </span>
      </label>
      <div className={ui.row}>
        <button type="submit" disabled={busy} className={ui.primary}>
          {busy ? "Saving…" : "Save"}
        </button>
      </div>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </form>
  );
}

export default function Profile() {
  const { data, error, reload, update } = useLoad<Me>("/me");
  return (
    <>
      <h1 className={ui.title}>My profile</h1>
      {data ? (
        <>
          <p className={ui.lead}>
            {data.name}
            {data.course && `, ${data.course}`}. To correct these, ask your administrator.
          </p>
          <ProfileForm me={data} onSaved={(me) => update(() => me)} />
        </>
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading your profile…</p>
      )}
    </>
  );
}
