import type { Metadata } from "next";
import Overview from "./overview";

export const metadata: Metadata = { title: "Overview | Study Assistant" };

export default function OverviewPage() {
  return <Overview />;
}
