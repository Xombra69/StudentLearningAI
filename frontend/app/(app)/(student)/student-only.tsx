"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import ui from "@/components/ui.module.css";
import { useSession } from "@/lib/session";

/** Only for a tidy screen: the backend itself refuses everyone who is not a student. */
export default function StudentOnly({ children }: { children: ReactNode }) {
  const { account } = useSession();
  const router = useRouter();
  const allowed = account.role === "student";

  useEffect(() => {
    if (!allowed) router.replace("/home");
  }, [allowed, router]);

  if (!allowed) return null;
  return (
    <>
      {children}
      <p className={`${ui.small} ${ui.more}`}>
        Still being built: the Library, Planner, Study, Notes, Chat, Quiz and Progress pages.
      </p>
    </>
  );
}
