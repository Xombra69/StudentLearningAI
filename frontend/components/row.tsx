import Link from "next/link";
import type { ReactNode } from "react";
import styles from "./row.module.css";
import ui from "./ui.module.css";

/** A list of boxes. Clicking anywhere on one opens its page. */
export function Rows({ label, children }: { label?: string; children: ReactNode }) {
  return (
    <ul className={styles.rows} aria-label={label}>
      {children}
    </ul>
  );
}

type Props = { href: string; name: ReactNode; about?: ReactNode; children?: ReactNode };

/** One box: a name, small text below it, and what belongs on the right. */
export function Row({ href, name, about, children }: Props) {
  return (
    <li>
      <Link href={href} className={styles.row}>
        <span className={styles.who}>
          <strong>{name}</strong>
          {about && <small>{about}</small>}
        </span>
        {children}
      </Link>
    </li>
  );
}

type ActionProps = { name: string; about: string; problem?: string; disabled: boolean; onClick: () => void };

/** A box that does something at once instead of opening a page. */
export function ActionRow({ name, about, problem, disabled, onClick }: ActionProps) {
  return (
    <li>
      <button type="button" className={styles.row} disabled={disabled} onClick={onClick}>
        <span className={styles.who}>
          <strong>{name}</strong>
          <small role="status">{about}</small>
        </span>
      </button>
      {problem && (
        <p role="alert" className={ui.problem}>
          {problem}
        </p>
      )}
    </li>
  );
}
