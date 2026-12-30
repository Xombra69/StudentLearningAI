"use client";

import { useState, type ReactNode, type SyntheticEvent } from "react";
import type { Account, Profile } from "@/lib/api";
import { AVATARS } from "@/lib/avatars";
import { explain, leave, useSession } from "@/lib/session";
import { setTheme, useTheme, type Theme } from "@/lib/theme";
import { useLoad } from "@/lib/use-load";
import Dropdown from "./dropdown";
import { Problem } from "./ui";
import ui from "./ui.module.css";
import styles from "./profile-bubble.module.css";

const LEAST = 25; // minutes
const MOST = 240;
const OPEN = "open-profile";
const ROLES = { student: "Student", faculty: "Faculty", admin: "Administrator" };
const THEMES: [Theme, string][] = [
  ["dark", "Dark"],
  ["light", "Light"],
];

/** Opens the bubble from anywhere on the page. */
export const openProfile = () => window.dispatchEvent(new Event(OPEN));

function StudentSettings({ me, onSaved }: { me: Profile; onSaved: (me: Profile) => void }) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function save(change: Partial<Profile>) {
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      onSaved(await request<Profile>("/me", "PATCH", change));
      setMessage({ ok: true, text: "Saved." });
    } catch (problem) {
      onSaved(me);
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  function saveLimit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    save({ daily_limit: Number(new FormData(event.currentTarget).get("limit")) });
  }

  return (
    <>
      <fieldset className={styles.avatars}>
        <legend>Picture</legend>
        {Object.entries(AVATARS).map(([id, avatar]) => (
          <label key={id} title={avatar.name}>
            <input
              type="radio"
              name="avatar"
              aria-label={avatar.name}
              checked={me.avatar === id}
              onChange={() => {
                onSaved({ ...me, avatar: id }); // at once, and back again if it cannot be saved
                save({ avatar: id });
              }}
            />
            <span aria-hidden="true">{avatar.picture}</span>
          </label>
        ))}
      </fieldset>
      <form onSubmit={saveLimit} className={styles.limit}>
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
        </label>
        <button type="submit" disabled={busy} className={ui.button}>
          Save
        </button>
      </form>
      <p className={styles.hint}>
        Between {LEAST} and {MOST}. You get a reminder to take a break when you reach it. It never
        stops you from studying.
      </p>
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </>
  );
}

function Bubble({
  account,
  path,
  picture,
  course,
  children,
}: {
  account: Account;
  path: string;
  picture?: string;
  course?: string;
  children?: ReactNode;
}) {
  const theme = useTheme();
  const [leaving, setLeaving] = useState(false);

  return (
    <Dropdown
      path={path}
      openOn={OPEN}
      buttonClass={styles.button}
      button={
        <>
          <span className={styles.hidden}>Profile of </span>
          <span className={styles.name}>{account.name}</span>
          <span aria-hidden="true" className={styles.picture}>
            {picture ?? account.name.trim().charAt(0).toUpperCase()}
          </span>
        </>
      }
    >
      <p>
        <strong>{account.name}</strong>
        <br />
        <span className={styles.hint}>{course || ROLES[account.role]}</span>
      </p>
      {children}
      <fieldset className={styles.themes}>
        <legend>Colours</legend>
        {THEMES.map(([id, name]) => (
          <label key={id}>
            <input
              type="radio"
              name="theme"
              checked={theme === id}
              onChange={() => setTheme(id)}
            />
            {name}
          </label>
        ))}
      </fieldset>
      <button
        type="button"
        disabled={leaving}
        className={ui.button}
        onClick={() => {
          setLeaving(true);
          leave().catch(() => setLeaving(false));
        }}
      >
        {leaving ? "Signing out…" : "Sign out"}
      </button>
    </Dropdown>
  );
}

function StudentBubble({ account, path }: { account: Account; path: string }) {
  const { data, error, reload, update } = useLoad<Profile>("/me");
  return (
    <Bubble
      account={account}
      path={path}
      picture={data ? AVATARS[data.avatar]?.picture : undefined}
      course={data?.course}
    >
      {data ? (
        <StudentSettings me={data} onSaved={(me) => update(() => me)} />
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading your profile…</p>
      )}
    </Bubble>
  );
}

export default function ProfileBubble({ path }: { path: string }) {
  const { account } = useSession();
  const Shown = account.role === "student" ? StudentBubble : Bubble;
  return <Shown account={account} path={path} />;
}
