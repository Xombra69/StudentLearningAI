import type { Metadata } from "next";
import FacultyDashboard from "./faculty-dashboard";

export const metadata: Metadata = { title: "Dashboard | Study Assistant" };

export default function FacultyDashboardPage() {
  return <FacultyDashboard />;
}
