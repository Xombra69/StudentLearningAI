import type { Metadata } from "next";
import Marks from "./marks";

export const metadata: Metadata = { title: "Marks | Study Assistant" };

export default function MarksPage() {
  return <Marks />;
}
