"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import ui from "@/components/ui.module.css";
import { useSession } from "@/lib/session";

const ROLES = { student: "Student", faculty: "Faculty", admin: "Administrator" };

/** Sends students to their first page. The other roles have no pages yet. */
export default function Welcome() {
  const { account } = useSession();
  const router = useRouter();
  const isStudent = account.role === "student";

  useEffect(() => {
    if (isStudent) router.replace("/today");
  }, [isStudent, router]);

  if (isStudent) return <p role="status">Opening your study page…</p>;
  return (
    <>
      <h1 className={ui.title}>Hello, {account.name}</h1>
      <p className={ui.lead}>Signed in as: {ROLES[account.role]}</p>
      <p className={ui.card}>
        Your account works. Your pages are still being built, so there is nothing else to use here
        yet.
      </p>
    </>
  );
}
