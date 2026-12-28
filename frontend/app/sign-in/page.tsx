import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { signInIsOpen } from "@/lib/config";
import SignInForm from "./sign-in-form";
import styles from "./sign-in.module.css";

export const metadata: Metadata = { title: "Sign in | Study Assistant" };

export default function SignInPage() {
  return (
    <div className={styles.page}>
      <Link href="/" className={styles.logo}>
        <Image src="/logo.svg" alt="Study Assistant home" width={240} height={40} priority />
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
