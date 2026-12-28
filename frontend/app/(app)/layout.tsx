import Session from "@/components/session";

export default function SignedInLayout({ children }: { children: React.ReactNode }) {
  return <Session>{children}</Session>;
}
