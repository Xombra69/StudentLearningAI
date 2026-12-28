import RoleOnly from "@/components/role-only";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <RoleOnly role="admin">{children}</RoleOnly>;
}
