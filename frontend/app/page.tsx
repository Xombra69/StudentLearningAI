import Image from "next/image";
import Link from "next/link";
import { signInIsOpen } from "@/lib/config";
import styles from "./page.module.css";

// Features of the existing Streamlit app that will move to this site.
const features = [
  { name: "Study notes", detail: "Clear notes written from your own files." },
  { name: "Ask your notes", detail: "Answers that come only from your material." },
  { name: "Quizzes", detail: "Practice questions that help find weak topics." },
  { name: "Study planner", detail: "Sessions that fit your deadlines and daily limit." },
  { name: "Progress", detail: "Your scores and mastery, topic by topic." },
  { name: "Next step", detail: "A suggestion for what to study with the time you have." },
];

export default function Home() {
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <Image src="/logo.svg" alt="Study Assistant" width={240} height={40} priority />
        {signInIsOpen && (
          <Link href="/sign-in" className={styles.signIn}>
            Sign in
          </Link>
        )}
      </header>
      <main>
        <section className={styles.intro}>
          <h1>Study smarter with your own notes</h1>
          <p>
            An AI study partner that explains your material, quizzes you on it and
            plans your time.
          </p>
        </section>
        <p className={styles.status} role="note">
          <strong>In development.</strong> This web version is being built.{" "}
          {signInIsOpen
            ? "You can sign in, but the features below don't work here yet."
            : "You can't sign in or use the features below here yet."}
        </p>
        <h2 className={styles.heading}>Features moving to this site</h2>
        <ul className={styles.features}>
          {features.map((feature) => (
            <li key={feature.name}>
              <h3>{feature.name}</h3>
              <p>{feature.detail}</p>
            </li>
          ))}
        </ul>
      </main>
    </div>
  );
}
