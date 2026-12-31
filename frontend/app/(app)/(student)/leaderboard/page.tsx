import type { Metadata } from "next";
import Leaderboard from "./leaderboard";

export const metadata: Metadata = { title: "Leaderboard | Study Assistant" };

export default function LeaderboardPage() {
  return <Leaderboard />;
}
