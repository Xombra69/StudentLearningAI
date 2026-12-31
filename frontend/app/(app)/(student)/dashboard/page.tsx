import type { Metadata } from "next";
import Dashboard from "./dashboard";

export const metadata: Metadata = { title: "Dashboard | Study Assistant" };

export default function DashboardPage() {
  return <Dashboard />;
}
