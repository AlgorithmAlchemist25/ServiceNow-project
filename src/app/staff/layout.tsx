import Link from "next/link";
import { LogoutButton, RequireRole } from "../SessionProvider";

export default function StaffLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen bg-[#F8F6FA]">

      <nav className="bg-[#35204D] text-white px-6 py-5 flex justify-between items-center">
        <h1 className="text-xl font-bold">
          UniGuide Staff
        </h1>

        <div className="flex items-center gap-6 text-sm font-medium">
          <Link
            href="/staff"
            className="hover:text-[#DDF477] transition"
          >
            Staff Dashboard
          </Link>

          <LogoutButton className="hover:text-[#DDF477] transition" />
        </div>
      </nav>

      <main>
        <RequireRole role="STAFF">{children}</RequireRole>
      </main>

    </div>
  );
}
