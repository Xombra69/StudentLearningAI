import type { Metadata } from "next";
import Announcements from "./announcements";

export const metadata: Metadata = { title: "Announcements | Study Assistant" };

export default function AnnouncementsPage() {
  return <Announcements />;
}
