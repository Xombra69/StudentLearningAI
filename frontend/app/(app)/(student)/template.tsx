import type { ReactNode } from "react";

/** One box around each page. Next.js keeps a page that was left, but hidden. Parts that finish
 * loading after that are not always hidden by themselves, so the box hides them all. */
export default function PageBox({ children }: { children: ReactNode }) {
  return <div>{children}</div>;
}
