"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type SyntheticEvent } from "react";
import Markdown from "@/components/markdown";
import { Problem } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { ChatMessage, LibraryFile, Subject } from "@/lib/api";
import { useSession } from "@/lib/session";
import { useJob } from "@/lib/use-job";
import { useLoad } from "@/lib/use-load";
import styles from "./chat.module.css";

function Message({ role, message }: Omit<ChatMessage, "id">) {
  return (
    <li className={role === "user" ? styles.question : styles.answer}>
      <p className={styles.who}>{role === "user" ? "You" : "Assistant"}</p>
      <div className={ui.text}>
        {role === "user" ? <p>{message}</p> : <Markdown text={message} />}
      </div>
    </li>
  );
}

export default function Chat() {
  const { account } = useSession();
  const chat = useLoad<ChatMessage[]>("/chat");
  const subjects = useLoad<Subject[]>("/subjects");
  const files = useLoad<LibraryFile[]>("/files");
  const job = useJob<{ answer: string }>("chat");

  // The question stays here until it is answered, so a failure or refresh does not lose it
  const key = `chat:${account.id}`;
  const [text, setText] = useState(() => sessionStorage.getItem(key) ?? "");
  const [error, setError] = useState("");
  const list = useRef<HTMLOListElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  const { clear, result } = job;
  const { reload } = chat;
  const busy = job.working || result !== null;

  function change(value: string) {
    setText(value);
    sessionStorage.setItem(key, value);
  }

  // Once the saved conversation has the answer, the question can go
  useEffect(() => {
    if (!result) return;
    reload().then(() => {
      sessionStorage.removeItem(key);
      setText("");
      clear();
    });
  }, [clear, key, reload, result]);

  // Show the latest question at the top, with room for its answer below
  const ready = Boolean(chat.data && subjects.data && files.data);
  const count = chat.data?.length;
  useEffect(() => {
    const questions = list.current?.querySelectorAll(`.${styles.question}`);
    questions?.[questions.length - 1]?.scrollIntoView({ block: "start" });
  }, [busy, count, ready]);

  function ask() {
    if (busy) return;
    if (!text.trim()) return setError("Type a question first.");
    setError("");
    const data = new FormData(box.current?.form ?? undefined);
    job.start("/chat", {
      question: text.trim(),
      detailed: data.get("style") === "detailed",
      subject_id: Number(data.get("subject")) || null,
    });
  }

  if (!chat.data || !subjects.data || !files.data) {
    const problem = chat.error || subjects.error || files.error;
    return (
      <>
        <h1 className={ui.title}>Ask your notes</h1>
        {problem ? (
          <Problem
            text={problem}
            onRetry={() => {
              chat.reload();
              subjects.reload();
              files.reload();
            }}
          />
        ) : (
          <p role="status">Loading your conversation…</p>
        )}
      </>
    );
  }

  const withFiles = subjects.data.filter((subject) =>
    files.data?.some((file) => file.subject_id === subject.id),
  );
  return (
    <>
      <h1 className={ui.title}>Ask your notes</h1>
      <p className={ui.lead}>
        Answers come only from the material in your <Link href="/library">library</Link>. Each
        question is answered on its own, so include what it is about.
      </p>
      <ol ref={list} role="log" aria-label="Conversation" className={styles.list}>
        {chat.data.length === 0 && !busy && (
          <Message
            role="assistant"
            message="Hi! Ask me anything about your study material, for example *What is RDF?* or *Explain SPARQL queries*."
          />
        )}
        {chat.data.map((message) => (
          <Message key={message.id} role={message.role} message={message.message} />
        ))}
        {busy && text && <Message role="user" message={text.trim()} />}
        {result && <Message role="assistant" message={result.answer} />}
      </ol>
      <p role="status" className={styles.status}>
        {job.working && (job.waiting ? "Waiting for the study server…" : "Searching your notes…")}
      </p>

      {files.data.length === 0 ? (
        <p className={ui.card}>
          Add study material to your <Link href="/library">library</Link> first.
        </p>
      ) : (
        <form
          onSubmit={(event: SyntheticEvent) => {
            event.preventDefault();
            ask();
          }}
          className={styles.form}
        >
          <p role="alert" className={ui.problem}>
            {error || job.error}
          </p>
          <div className={styles.options}>
            <label className={ui.field}>
              <span className={styles.hidden}>Subject</span>
              <select name="subject">
                <option value="">All subjects</option>
                {withFiles.map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.name}
                  </option>
                ))}
              </select>
            </label>
            <fieldset className={`${ui.chips} ${styles.style}`}>
              <legend className={styles.hidden}>Answer style</legend>
              <label>
                <input type="radio" name="style" value="brief" />
                Brief
              </label>
              <label>
                <input type="radio" name="style" value="detailed" defaultChecked />
                Detailed
              </label>
            </fieldset>
          </div>
          <div className={styles.ask}>
            <label className={ui.field}>
              <span className={styles.hidden}>Your question</span>
              <textarea
                ref={box}
                rows={2}
                maxLength={2000}
                placeholder="Ask a question about your notes"
                value={busy ? "" : text}
                readOnly={busy} // unlike "disabled", this keeps the cursor here
                onChange={(event) => change(event.target.value)}
                onKeyDown={(event) => {
                  // Enter sends. Shift+Enter starts a new line, and Enter can also pick a
                  // suggestion while typing Telugu or Hindi
                  if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
                  event.preventDefault();
                  ask();
                }}
              />
            </label>
            <button type="submit" aria-disabled={busy} className={ui.primary}>
              Ask
            </button>
          </div>
        </form>
      )}
    </>
  );
}
