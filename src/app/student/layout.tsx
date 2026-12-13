import Link from "next/link";
import { LogoutButton, RequireRole } from "../SessionProvider";

export default function StudentLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen bg-[#F8F6FA]">

      <nav className="bg-[#35204D] text-white px-6 py-5 flex justify-between items-center">
        <h1 className="text-xl font-bold">
          UniGuide
        </h1>

        <div className="flex items-center gap-6 text-sm font-medium">
          <Link
            href="/student"
            className="hover:text-[#DDF477] transition"
          >
            Student Dashboard
          </Link>

          <LogoutButton className="hover:text-[#DDF477] transition" />
        </div>
      </nav>

      <main>
        <RequireRole role="STUDENT">{children}</RequireRole>
      </main>

    </div>
  );
}
