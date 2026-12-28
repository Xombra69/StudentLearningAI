"use client";

import Link from "next/link";
import { useEffect } from "react";
import type { Profile } from "@/lib/api";
import { AVATARS, PROFILE_CHANGED } from "@/lib/avatars";
import { useLoad } from "@/lib/use-load";

export default function ProfileLink({ current }: { current: boolean }) {
  const { data, reload } = useLoad<Profile>("/me");

  useEffect(() => {
    window.addEventListener(PROFILE_CHANGED, reload);
    return () => window.removeEventListener(PROFILE_CHANGED, reload);
  }, [reload]);

  return (
    <Link href="/profile" aria-current={current ? "page" : undefined}>
      {data && <span aria-hidden="true">{AVATARS[data.avatar]?.picture} </span>}
      Profile
    </Link>
  );
}
