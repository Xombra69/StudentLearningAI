import type { Metadata } from "next";
import { APPLY_THEME } from "@/lib/apply-theme";
import "./globals.css";

export const metadata: Metadata = {
  title: "Study Assistant",
  description: "An AI study partner that works from your own notes.",
  // Keep the unfinished site out of search engines. Remove at launch.
  robots: { index: false, follow: false },
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    // The script changes <html> before React starts, which React would otherwise report
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: APPLY_THEME }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
