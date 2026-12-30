"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import type { Account } from "@/lib/api";
import { useSession } from "@/lib/session";

/** Only for a tidy screen: the backend itself refuses everyone who has another role. */
export default function RoleOnly({ role, children }: { role: Account["role"]; children: ReactNode }) {
  const { account } = useSession();
  const router = useRouter();
  const path = usePathname();
  const allowed = account.role === role;

  useEffect(() => {
    if (allowed) return;
    // Teachers who open the students' quiz page are looking for their own
    router.replace(account.role === "faculty" && path === "/quiz" ? "/class-quizzes" : "/home");
  }, [account.role, allowed, path, router]);

  if (!allowed) return null;
  return children;
}
