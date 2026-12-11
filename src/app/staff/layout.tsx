import Link from "next/link";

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

          <Link
            href="/"
            className="hover:text-[#DDF477] transition"
          >
            Logout
          </Link>
        </div>
      </nav>

      <main>
        {children}
      </main>

    </div>
  );
}
