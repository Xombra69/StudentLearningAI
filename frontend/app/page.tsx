import Link from "next/link";
import Logo from "@/components/logo";
import { signInIsOpen } from "@/lib/config";
import styles from "./page.module.css";

const features = [
  { name: "Study notes", detail: "Clear notes written from your own files." },
  { name: "Ask your notes", detail: "Answers that come only from your material." },
  { name: "Quizzes", detail: "Practice questions that help find weak topics." },
  { name: "Progress", detail: "Your scores and mastery, topic by topic." },
];

export default function Home() {
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <Logo />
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
            An AI study partner that explains your material and quizzes you on it.
          </p>
        </section>
        <h2 className={styles.heading}>What you can do</h2>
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
