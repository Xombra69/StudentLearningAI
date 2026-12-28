import type { Metadata } from "next";
import Welcome from "./welcome";

export const metadata: Metadata = { title: "Home | Study Assistant" };

export default function HomePage() {
  return <Welcome />;
}
