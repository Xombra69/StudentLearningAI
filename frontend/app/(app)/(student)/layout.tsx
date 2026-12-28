import RoleOnly from "@/components/role-only";

export default function StudentLayout({ children }: { children: React.ReactNode }) {
  return <RoleOnly role="student">{children}</RoleOnly>;
}
