"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useSession } from "@/lib/session";

const FIRST_PAGE = { student: "/dashboard", faculty: "/faculty", admin: "/administrator" };

/** Sends people to the first page of their role. */
export default function Welcome() {
  const { account } = useSession();
  const router = useRouter();
  const first = FIRST_PAGE[account.role];

  useEffect(() => router.replace(first), [first, router]);

  return <p role="status">Opening your first page…</p>;
}
