import Link from "next/link";
import type { ReactNode } from "react";
import styles from "./row.module.css";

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
