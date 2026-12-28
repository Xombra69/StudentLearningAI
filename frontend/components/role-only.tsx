"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import type { Account } from "@/lib/api";
import { useSession } from "@/lib/session";

/** Only for a tidy screen: the backend itself refuses everyone who has another role. */
export default function RoleOnly({ role, children }: { role: Account["role"]; children: ReactNode }) {
  const { account } = useSession();
  const router = useRouter();
  const allowed = account.role === role;

  useEffect(() => {
    if (!allowed) router.replace("/home");
  }, [allowed, router]);

  if (!allowed) return null;
  return children;
}
