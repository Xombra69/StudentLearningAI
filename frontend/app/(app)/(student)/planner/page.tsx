import type { Metadata } from "next";
import Planner from "./planner";

export const metadata: Metadata = { title: "Planner | Study Assistant" };

export default function PlannerPage() {
  return <Planner />;
}
