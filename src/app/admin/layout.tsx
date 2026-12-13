import Link from "next/link";
import { LogoutButton, RequireRole } from "../SessionProvider";

export default function AdminLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen bg-[#F8F6FA]">

      <nav className="bg-[#35204D] text-white px-6 py-5 flex flex-wrap items-center justify-between gap-4">

        <h1 className="text-xl font-bold">
          UniGuide Admin
        </h1>

        <div className="flex items-center gap-8 text-sm font-medium">

          <Link
            href="/admin/analytics"
            className="hover:text-[#DDF477] transition"
          >
            Service Analytics
          </Link>

          <Link
            href="/admin/manage"
            className="hover:text-[#DDF477] transition"
          >
            Management
          </Link>

          <Link
            href="/admin/rules"
            className="hover:text-[#DDF477] transition"
          >
            Routing Rules
          </Link>

          <LogoutButton className="hover:text-[#DDF477] transition" />

        </div>
      </nav>

      <main>
        <RequireRole role="ADMIN">{children}</RequireRole>
      </main>

    </div>
  );
}
