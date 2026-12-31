"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { mayLeave } from "@/lib/unsaved";
import { leave, SessionProvider, useAccount } from "@/lib/session";
import Icon, { type IconName } from "./icon";
import Logo from "./logo";
import Notifications from "./notifications";
import ProfileBubble from "./profile-bubble";
import { Problem } from "./ui";
import ui from "./ui.module.css";
import styles from "./session.module.css";

const SLOW = 5_000; // milliseconds before we explain the wait

type Page = { href: string; icon: IconName; name: string };

const ANNOUNCEMENTS: Page = { href: "/announcements", icon: "announcements", name: "Announcements" };

const STUDENT_PAGES: Page[] = [
  { href: "/dashboard", icon: "subjects", name: "Dashboard" },
  { href: "/notes", icon: "notes", name: "Notes" },
  { href: "/chat", icon: "chat", name: "Chat" },
  { href: "/quiz", icon: "quiz", name: "Quiz" },
  { href: "/my-assignments", icon: "assignments", name: "Assignments" },
  { href: "/progress", icon: "progress", name: "Progress" },
  { href: "/marks", icon: "marks", name: "Marks" },
  { href: "/leaderboard", icon: "leaderboard", name: "Leaderboard" },
  { href: "/registration", icon: "study", name: "Course registration" },
  ANNOUNCEMENTS,
];

const FACULTY_PAGES: Page[] = [
  { href: "/faculty", icon: "subjects", name: "Dashboard" },
  { href: "/teaching", icon: "study", name: "My subjects" },
  { href: "/attendance", icon: "today", name: "Attendance" },
  { href: "/exams", icon: "marks", name: "Exams" },
  { href: "/assignments", icon: "assignments", name: "Assignments" },
  { href: "/class-quizzes", icon: "quiz", name: "Class quizzes" },
  { href: "/support", icon: "people", name: "Student support" },
  { href: "/practice", icon: "progress", name: "Shared practice" },
  ANNOUNCEMENTS,
];

const ADMIN_PAGES: Page[] = [
  { href: "/administrator", icon: "subjects", name: "Dashboard" },
  { href: "/overview", icon: "progress", name: "Overview" },
  { href: "/people", icon: "people", name: "People" },
  { href: "/courses", icon: "study", name: "Courses" },
  ANNOUNCEMENTS,
  { href: "/activity", icon: "notes", name: "Activity" },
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

  // Only matters on small screens. On large ones the menu is always there
  const [open, setOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const opener = menuButton.current;
    const large = window.matchMedia("(min-width: 60rem)");
    const close = () => setOpen(false);
    const escape = (event: KeyboardEvent) => event.key === "Escape" && close();
    closeButton.current?.focus();
    large.addEventListener("change", close);
    window.addEventListener("keydown", escape);
    return () => {
      large.removeEventListener("change", close);
      window.removeEventListener("keydown", escape);
      opener?.focus();
    };
  }, [open]);

  return (
    <div className={styles.shell}>
      <div className={open ? `${styles.side} ${styles.open}` : styles.side}>
        <div className={styles.brand}>
          <Logo />
          <button
            ref={closeButton}
            type="button"
            aria-label="Close menu"
            className={styles.iconButton}
            onClick={() => setOpen(false)}
          >
            <Icon name="close" />
          </button>
        </div>
        {account && (
          <nav aria-label="Pages" className={styles.nav}>
            {PAGES[account.role].map((page) => (
              <Link
                key={page.href}
                href={page.href}
                aria-current={path === page.href ? "page" : undefined}
                onClick={(event) => (mayLeave() ? setOpen(false) : event.preventDefault())}
              >
                <Icon name={page.icon} />
                {page.name}
              </Link>
            ))}
          </nav>
        )}
      </div>
      {open && <div className={styles.shade} onClick={() => setOpen(false)} />}
      <div className={styles.content} inert={open}>
        <header className={styles.top}>
          <button
            ref={menuButton}
            type="button"
            aria-label="Open menu"
            aria-expanded={open}
            className={styles.iconButton}
            onClick={() => setOpen(true)}
          >
            <Icon name="menu" />
          </button>
          <div className={styles.right}>
            {account ? (
              <SessionProvider account={account}>
                {account.role === "student" && <Notifications path={path} />}
                <ProfileBubble path={path} />
              </SessionProvider>
            ) : (
              <button type="button" onClick={leave} className={ui.button}>
                Sign out
              </button>
            )}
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
    </div>
  );
}
