import type { Metadata } from "next";
import Chat from "./chat";

export const metadata: Metadata = { title: "Chat | Study Assistant" };

export default function ChatPage() {
  return <Chat />;
}
