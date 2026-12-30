"use client";

import { useEffect } from "react";
import { openProfile } from "@/components/profile-bubble";
import { Problem, TodayBar } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Schedule, StudySession, Subject, Task, Today } from "@/lib/api";
import { useJob } from "@/lib/use-job";
import { useLoad } from "@/lib/use-load";
import AddTask from "./add-task";
import BuildSchedule from "./build-schedule";
import Sessions from "./sessions";
import Tasks from "./tasks";

export default function Planner() {
  const today = useLoad<Today>("/today");
  const subjects = useLoad<Subject[]>("/subjects");
  const tasks = useLoad<Task[]>("/tasks");
  const sessions = useLoad<StudySession[]>("/sessions");
  const building = useJob<Schedule>("schedule");

  const { reload: reloadToday } = today;
  const { reload: reloadTasks } = tasks;
  const { reload: reloadSessions } = sessions;
  const { forget, result } = building;

  // A new schedule is ready: show its sessions
  useEffect(() => {
    if (!result) return;
    forget();
    reloadSessions();
    reloadTasks();
  }, [forget, reloadSessions, reloadTasks, result]);

  function changed() {
    building.clear();
    reloadToday();
    reloadTasks();
    reloadSessions();
  }

  const names = new Map(subjects.data?.map((subject) => [subject.id, subject.name]));
  const error = tasks.error || sessions.error;

  return (
    <>
      <h1 className={ui.title}>Study planner</h1>
      <p className={ui.lead}>
        Add your deadlines, and I&apos;ll build a timetable of 25-minute sessions with breaks, inside
        your daily limit. You can change the limit in your{" "}
        <button type="button" className={ui.link} onClick={openProfile}>
          profile
        </button>
        .
      </p>
      {today.data && <TodayBar today={today.data} />}

      <AddTask subjects={subjects.data ?? []} onAdded={changed} />

      {!tasks.data || !sessions.data ? (
        error ? (
          <Problem text={error} onRetry={changed} />
        ) : (
          <p role="status">Loading your plan…</p>
        )
      ) : (
        <>
          <Tasks tasks={tasks.data} names={names} onChange={changed} />
          <BuildSchedule tasks={tasks.data} names={names} job={building} />
          <Sessions
            sessions={sessions.data.filter((session) => session.state !== "done")}
            names={names}
            onChange={changed}
          />
        </>
      )}
    </>
  );
}
