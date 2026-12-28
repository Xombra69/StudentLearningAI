"use client";

import { useState, type SyntheticEvent } from "react";
import ui from "@/components/ui.module.css";
import type { PlanResult, Subject, SubjectDetail } from "@/lib/api";
import { explain, useSession } from "@/lib/session";
import { useJob } from "@/lib/use-job";
import styles from "./subjects.module.css";

const MOST_TOPICS = 30;
const LONGEST_TOPIC = 200;

type Props = {
  subject: Subject;
  hasFiles: boolean;
  onPlanned: (subject: Subject) => void;
};

export default function PlanForm({ subject, hasFiles, onPlanned }: Props) {
  const { request } = useSession();
  const suggestion = useJob<{ topics: string[] }>("topics", String(subject.id));
  const [count, setCount] = useState(8);
  // What the student typed. Until then, the suggested topics are shown
  const [typed, setTyped] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [messages, setMessages] = useState<PlanResult["messages"]>([]);

  const text = typed ?? suggestion.result?.topics.join("\n") ?? "";

  function suggest() {
    setTyped(null);
    setMessages([]);
    suggestion.start(`/subjects/${subject.id}/suggest-topics`, { count });
  }

  async function create(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const topics = text
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    setMessages([]);
    if (topics.length === 0) return setError("Enter at least one topic.");
    if (topics.length > MOST_TOPICS) return setError(`Use ${MOST_TOPICS} topics or fewer.`);
    if (topics.some((topic) => topic.length > LONGEST_TOPIC)) {
      return setError(`Keep each topic under ${LONGEST_TOPIC} characters.`);
    }
    setError("");
    setBusy(true);
    try {
      const result = await request<PlanResult>(`/subjects/${subject.id}/plan`, "POST", {
        topics,
        exam_date: data.get("exam"),
        minutes_per_topic: Number(data.get("minutes")),
        start_time: data.get("start"),
      });
      setMessages(result.messages);
      setTyped(null);
      suggestion.clear();
      onPlanned(await request<SubjectDetail>(`/subjects/${subject.id}`));
    } catch (problem) {
      setError(explain(problem));
    }
    setBusy(false);
  }

  return (
    <form onSubmit={create} className={styles.form}>
      <p className={ui.small}>
        Your topics are spread over the weeks before the exam, with the last days kept for revision.
        {subject.topics_total > 0 &&
          " Tasks from your earlier plan are replaced, except topics you have already started."}
      </p>
      <div className={ui.row}>
        <label className={ui.field}>
          Topics to suggest
          <input
            type="number"
            min={4}
            max={15}
            value={count}
            onChange={(event) => setCount(Number(event.target.value))}
          />
        </label>
        <button
          type="button"
          className={ui.button}
          disabled={!hasFiles || suggestion.working || busy || !(count >= 4 && count <= 15)}
          onClick={suggest}
        >
          {suggestion.working ? "Reading your notes…" : "Suggest topics from my notes"}
        </button>
      </div>
      {!hasFiles && (
        <p className={ui.small}>
          This subject has no files to read yet. Add some on the Library page, or type your own topics
          below.
        </p>
      )}
      <p role="alert" className={ui.problem}>
        {suggestion.error}
      </p>
      <label className={ui.field}>
        Topics, one per line. Edit, remove or add your own.
        <textarea
          rows={8}
          value={text}
          disabled={suggestion.working}
          onChange={(event) => setTyped(event.target.value)}
        />
      </label>
      <div className={ui.row}>
        <label className={ui.field}>
          Exam date
          <input key={subject.exam_date} name="exam" type="date" required defaultValue={subject.exam_date ?? ""} />
        </label>
        <label className={ui.field}>
          Time per topic
          <select name="minutes" defaultValue={50}>
            {[25, 50, 75, 100].map((minutes) => (
              <option key={minutes} value={minutes}>
                {minutes} minutes
              </option>
            ))}
          </select>
        </label>
        <label className={ui.field}>
          Start studying at
          <input name="start" type="time" required defaultValue="18:00" />
        </label>
      </div>
      <p role="alert" className={ui.problem}>
        {error}
      </p>
      <div className={ui.row}>
        <button type="submit" disabled={busy || suggestion.working} className={ui.primary}>
          {busy ? "Building your plan…" : "Create plan"}
        </button>
      </div>
      <div role="status">
        {messages.map((message) => (
          <p key={message.text} className={message.kind === "success" ? ui.success : ui.small}>
            {message.text}
          </p>
        ))}
      </div>
    </form>
  );
}
