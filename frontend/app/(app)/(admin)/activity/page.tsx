import type { Metadata } from "next";
import Activity from "./activity";

export const metadata: Metadata = { title: "Activity | Study Assistant" };

export default function ActivityPage() {
  return <Activity />;
}
