"use client";

import Link from "next/link";
import { mayLeave } from "@/lib/unsaved";
import ui from "./ui.module.css";

/** The way back to the list, at the top of a page about one thing. */
export default function Back({ href, children }: { href: string; children: string }) {
  return (
    <p className={ui.back}>
      <Link href={href} onClick={(event) => mayLeave() || event.preventDefault()}>
        ← {children}
      </Link>
    </p>
  );
}
