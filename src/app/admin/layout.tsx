import Link from "next/link";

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
            href="/admin/rules"
            className="hover:text-[#DDF477] transition"
          >
            Routing Rules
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
