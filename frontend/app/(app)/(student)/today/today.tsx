"use client";

import { Problem, Stats } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { Today as TodayInfo } from "@/lib/api";
import { useSession } from "@/lib/session";
import { useLoad } from "@/lib/use-load";

function greeting(hour: number) {
  if (hour < 12) return "Good morning";
  return hour < 17 ? "Good afternoon" : "Good evening";
}

export default function Today() {
  const { account } = useSession();
  const { data, error, reload } = useLoad<TodayInfo>("/today", 60);
  return (
    <>
      <h1 className={ui.title}>
        {greeting(new Date().getHours())}, {account.name.split(" ")[0]}
      </h1>
      <p className={ui.lead}>Here is how your practice is going.</p>
      {data ? (
        <Stats
          items={[
            { name: "Quizzes taken", value: data.quizzes },
            { name: "Average score", value: data.average === null ? "–" : `${data.average}%` },
          ]}
        />
      ) : error ? (
        <Problem text={error} onRetry={reload} />
      ) : (
        <p role="status">Loading your numbers…</p>
      )}
    </>
  );
}
