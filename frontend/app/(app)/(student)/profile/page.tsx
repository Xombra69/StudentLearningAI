import type { Metadata } from "next";
import Profile from "./profile";

export const metadata: Metadata = { title: "Profile | Study Assistant" };

export default function ProfilePage() {
  return <Profile />;
}
