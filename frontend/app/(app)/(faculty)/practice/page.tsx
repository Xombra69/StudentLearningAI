import type { Metadata } from "next";
import Practice from "./practice";

export const metadata: Metadata = { title: "Shared practice | Study Assistant" };

export default function PracticePage() {
  return <Practice />;
}
