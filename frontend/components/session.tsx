"use client";

import { signOut } from "firebase/auth";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { auth } from "@/lib/firebase";
import { SessionProvider, useAccount } from "@/lib/session";
import ProfileLink from "./profile-link";
import Reminders from "./reminders";
import { Problem } from "./ui";
import styles from "./session.module.css";

const SLOW = 5_000; // milliseconds before we explain the wait

const STUDENT_PAGES = [
  { href: "/today", name: "Today" },
  { href: "/subjects", name: "Subjects" },
  { href: "/library", name: "Library" },
  { href: "/planner", name: "Planner" },
  { href: "/study", name: "Study" },
  { href: "/notes", name: "Notes" },
  { href: "/chat", name: "Chat" },
  { href: "/quiz", name: "Quiz" },
  { href: "/progress", name: "Progress" },
  { href: "/marks", name: "Marks" },
];

const FACULTY_PAGES = [{ href: "/teaching", name: "My courses" }];

const ADMIN_PAGES = [
  { href: "/overview", name: "Overview" },
  { href: "/people", name: "People" },
  { href: "/courses", name: "Courses" },
  { href: "/activity", name: "Activity" },
];

const PAGES = { student: STUDENT_PAGES, faculty: FACULTY_PAGES, admin: ADMIN_PAGES };

function Loading() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW);
    return () => clearTimeout(timer);
  }, []);
  return (
    <p role="status">
      {slow
        ? "The study server is waking up. This can take about a minute."
        : "Loading your account…"}
    </p>
  );
}

/** The frame around every signed-in page. */
export default function Session({ children }: { children: ReactNode }) {
  const { view, retry } = useAccount();
  const path = usePathname();
  const account = view.kind === "ready" ? view.account : null;

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <Image src="/logo.svg" alt="Study Assistant" width={240} height={40} priority />
        {account && (
          <nav aria-label="Pages" className={styles.nav}>
            {PAGES[account.role].map((page) => (
              <Link
                key={page.href}
                href={page.href}
                aria-current={path === page.href ? "page" : undefined}
              >
                {page.name}
              </Link>
            ))}
            {account.role === "student" && (
              <SessionProvider account={account}>
                <ProfileLink current={path === "/profile"} />
              </SessionProvider>
            )}
          </nav>
        )}
        <div className={styles.right}>
          {account?.role === "student" && (
            <SessionProvider account={account}>
              <Reminders path={path} />
            </SessionProvider>
          )}
          <button type="button" onClick={() => signOut(auth())} className={styles.signOut}>
            Sign out
          </button>
        </div>
      </header>
      <main aria-busy={view.kind === "loading"}>
        {view.kind === "loading" && <Loading />}
        {view.kind === "problem" && (
          <Problem text={view.text} onRetry={view.canRetry ? retry : undefined} />
        )}
        {account && <SessionProvider account={account}>{children}</SessionProvider>}
      </main>
    </div>
  );
}
