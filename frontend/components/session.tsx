"use client";

import { signOut } from "firebase/auth";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { auth } from "@/lib/firebase";
import { SessionProvider, useAccount } from "@/lib/session";
import { Problem } from "./ui";
import styles from "./session.module.css";

const SLOW = 5_000; // milliseconds before we explain the wait

const STUDENT_PAGES = [
  { href: "/today", name: "Today" },
  { href: "/subjects", name: "Subjects" },
  { href: "/library", name: "Library" },
];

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
  const pages = view.kind === "ready" && view.account.role === "student" ? STUDENT_PAGES : [];

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <Image src="/logo.svg" alt="Study Assistant" width={240} height={40} priority />
        {pages.length > 0 && (
          <nav aria-label="Pages" className={styles.nav}>
            {pages.map((page) => (
              <Link
                key={page.href}
                href={page.href}
                aria-current={path === page.href ? "page" : undefined}
              >
                {page.name}
              </Link>
            ))}
          </nav>
        )}
        <button type="button" onClick={() => signOut(auth())} className={styles.signOut}>
          Sign out
        </button>
      </header>
      <main aria-busy={view.kind === "loading"}>
        {view.kind === "loading" && <Loading />}
        {view.kind === "problem" && (
          <Problem text={view.text} onRetry={view.canRetry ? retry : undefined} />
        )}
        {view.kind === "ready" && (
          <SessionProvider account={view.account}>{children}</SessionProvider>
        )}
      </main>
    </div>
  );
}
