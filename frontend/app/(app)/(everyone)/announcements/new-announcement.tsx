"use client";

import { useState, type SyntheticEvent } from "react";
import admin from "@/components/admin.module.css";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Announcement, CourseName } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";

const EVERYONE = "everyone";

export default function NewAnnouncement({ onPosted }: { onPosted: (all: Announcement[]) => void }) {
  const { account, request } = useSession();
  const isAdmin = account.role === "admin";
  const courses = useLoad<CourseName[]>(isAdmin ? "/admin/courses" : "/teaching/courses");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ ok: true, text: "" });

  async function post(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const to = String(data.get("to"));
    setBusy(true);
    setMessage({ ok: true, text: "" });
    try {
      onPosted(
        await request<Announcement[]>("/announcements", "POST", {
          course_id: to === EVERYONE ? null : Number(to),
          title: String(data.get("title")).trim(),
          body: String(data.get("body")).trim(),
        }),
      );
      form.reset();
      setMessage({ ok: true, text: "Posted. Students have been notified." });
    } catch (problem) {
      setMessage({ ok: false, text: explain(problem) });
    }
    setBusy(false);
  }

  if (courses.data === null) {
    return courses.error ? (
      <Problem text={courses.error} onRetry={courses.reload} />
    ) : (
      <p role="status">Loading your subjects…</p>
    );
  }
  if (!isAdmin && courses.data.length === 0) {
    return <p className={ui.card}>You can post here once an administrator adds you to a subject.</p>;
  }
  return (
    <section className={ui.card} aria-labelledby="new-announcement">
      <h2 id="new-announcement">New announcement</h2>
      <p className={ui.small}>
        It cannot be changed afterwards, but you can remove it. The title also appears on students&apos;
        phones, so keep private matters out of it.
      </p>
      <form onSubmit={post} className={`${admin.form} ${admin.space}`}>
        <div className={admin.fields}>
          <label className={ui.field}>
            For
            <select name="to" required defaultValue="">
              <option value="" disabled>
                Choose…
              </option>
              {isAdmin && <option value={EVERYONE}>The whole college</option>}
              {courses.data.map((course) => (
                <option key={course.id} value={course.id}>
                  {[course.code, course.name, course.term].filter(Boolean).join(" · ")}
                </option>
              ))}
            </select>
          </label>
          <label className={ui.field}>
            Title
            <input name="title" required maxLength={200} autoComplete="off" />
          </label>
        </div>
        <label className={ui.field}>
          Text
          <textarea name="body" required rows={4} maxLength={5000} />
        </label>
        <div className={ui.row}>
          <button type="submit" disabled={busy} className={ui.primary}>
            {busy ? "Posting…" : "Post announcement"}
          </button>
        </div>
        <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
          {message.text}
        </p>
      </form>
    </section>
  );
}
