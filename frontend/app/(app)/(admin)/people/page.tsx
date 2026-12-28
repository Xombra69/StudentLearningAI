import type { Metadata } from "next";
import People from "./people";

export const metadata: Metadata = { title: "People | Study Assistant" };

export default function PeoplePage() {
  return <People />;
}
