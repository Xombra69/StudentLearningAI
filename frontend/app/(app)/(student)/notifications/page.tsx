import type { Metadata } from "next";
import Notifications from "./notifications";

export const metadata: Metadata = { title: "Notifications | Study Assistant" };

export default function NotificationsPage() {
  return <Notifications />;
}
