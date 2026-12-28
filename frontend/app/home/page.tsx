import type { Metadata } from "next";
import AccountHome from "./account-home";

export const metadata: Metadata = { title: "Home | Study Assistant" };

export default function HomePage() {
  return <AccountHome />;
}
