import type { Metadata } from "next";
import Link from "next/link";
import Logo from "@/components/logo";
import { signInIsOpen } from "@/lib/config";
import SignInForm from "./sign-in-form";
import styles from "./sign-in.module.css";

export const metadata: Metadata = { title: "Sign in | Study Assistant" };

export default function SignInPage() {
  return (
    <div className={styles.page}>
      <Link href="/" className={styles.logo}>
        <Logo label="Study Assistant home" />
      </Link>
      <main className={styles.card}>
        <h1>Sign in</h1>
        {signInIsOpen ? (
          <SignInForm />
        ) : (
          <p className={styles.hint}>Sign-in isn&apos;t open yet. This site is still being built.</p>
        )}
      </main>
    </div>
  );
}
