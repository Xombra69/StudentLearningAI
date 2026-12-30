import type { Metadata } from "next";
import Support from "./support";

export const metadata: Metadata = { title: "Student support | Study Assistant" };

export default function SupportPage() {
  return <Support />;
}
