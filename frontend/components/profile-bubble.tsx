"use client";

import { useState, type ReactNode } from "react";
import type { Account, Profile } from "@/lib/api";
import { AVATARS } from "@/lib/avatars";
import { explain, leave, useSession } from "@/lib/session";
import { setTheme, useTheme, type Theme } from "@/lib/theme";
import { square } from "@/lib/photos";
import { pictureChanged, useLoad } from "@/lib/use-load";
import Dropdown from "./dropdown";
import Picture from "./picture";
import PrivacyNotice from "./privacy-notice";
import { Problem } from "./ui";
import ui from "./ui.module.css";
import styles from "./profile-bubble.module.css";

const ROLES = { student: "Student", faculty: "Faculty", admin: "Administrator" };
const THEMES: [Theme, string][] = [
  ["dark", "Dark"],
  ["light", "Light"],
];

function StudentSettings({ me, onSaved }: { me: Profile; onSaved: (me: Profile) => void }) {
  const { request } = useSession();
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function save(send: () => Promise<Profile>) {
    setMessage({ ok: true, text: "" });
    try {
      onSaved(await send());
      pictureChanged();
      setMessage({ ok: true, text: "Saved." });
    } catch (problem) {
      onSaved(me);
      setMessage({ ok: false, text: explain(problem) });
    }
  }

  async function choose(file: File) {
    setMessage({ ok: true, text: "Saving your photo…" });
    const small = await square(file);
    if (!small) {
      setMessage({ ok: false, text: "This file cannot be opened as a photo. Choose a JPG or PNG." });
      return;
    }
    const form = new FormData();
    form.append("file", small);
    await save(() => request<Profile>("/me/photo", "PUT", form));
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
                checked={!me.photo && me.avatar === id}
                onChange={() => {
                  onSaved({ ...me, avatar: id, photo: null }); // at once, and back again if it cannot be saved
                  save(() => request<Profile>("/me", "PATCH", { avatar: id }));
                }}
              />
              <span aria-hidden="true">{avatar.picture}</span>
            </label>
          ))}
          <label title="Your own photo" className={me.photo ? styles.chosen : undefined}>
            <input
              type="file"
              accept="image/*"
              aria-label={me.photo ? "Change your photo" : "Use your own photo"}
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = ""; // so that the same photo can be chosen again
                if (file) choose(file);
              }}
            />
            {me.photo ? (
              <Picture avatar={me.avatar} photo={me.photo} />
            ) : (
              <svg viewBox="0 0 24 24" aria-hidden="true" className={styles.camera}>
                <path d="M4 8h3l2-3h6l2 3h3v11H4z" />
                <circle cx="12" cy="13" r="3.5" />
              </svg>
            )}
          </label>
        </fieldset>
        <p className={styles.hint}>
          Click the {me.photo ? "photo to change it" : "camera to use your own photo"}. Classmates see your
          picture only on a leaderboard you joined. Administrators can see your photo.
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
  picture?: ReactNode;
  course?: string;
  children?: ReactNode;
}) {
  const theme = useTheme();
  const [leaving, setLeaving] = useState(false);

  return (
    <Dropdown
      path={path}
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
    <>
      {data?.notice_seen === false && <PrivacyNotice />}
      <Bubble
        account={account}
        path={path}
        picture={data ? <Picture avatar={data.avatar} photo={data.photo} /> : undefined}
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
    </>
  );
}

export default function ProfileBubble({ path }: { path: string }) {
  const { account } = useSession();
  const Shown = account.role === "student" ? StudentBubble : Bubble;
  return <Shown account={account} path={path} />;
}
