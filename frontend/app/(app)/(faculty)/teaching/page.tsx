import type { Metadata } from "next";
import Teaching from "./teaching";

export const metadata: Metadata = { title: "My courses | Study Assistant" };

export default function TeachingPage() {
  return <Teaching />;
}
