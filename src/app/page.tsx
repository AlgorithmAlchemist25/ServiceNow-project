"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import ThemeToggle from "./ThemeToggle";

export default function LoginPage() {
  const router = useRouter();

  const [role, setRole] = useState("student");
  const [userId, setUserId] = useState("");
  const [password, setPassword] = useState("");

  const handleLogin = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();

    if (!userId.trim() || !password.trim()) {
      alert("Please enter your ID/email and password.");
      return;
    }

    if (role === "student") {
      router.push("/student");
    } else if (role === "staff") {
      router.push("/staff");
    } else {
      router.push("/admin/analytics");
    }
  };

  return (
    <main className="min-h-screen bg-[#F8F6FA] dark:bg-slate-950 flex items-center justify-center p-5 transition-colors duration-300 relative">
      <div className="absolute top-5 right-5">
        <ThemeToggle />
      </div>

      <div className="w-full max-w-md bg-white dark:bg-slate-800 rounded-3xl shadow-lg border border-[#EAE5EF] dark:border-slate-700 p-8 transition-colors duration-300">
        <div className="text-center mb-8">
          <div className="w-14 h-14 rounded-2xl bg-[#35204D] text-white flex items-center justify-center text-2xl font-bold mx-auto mb-4">
            U
          </div>

          <h1 className="text-3xl font-bold text-[#35204D] dark:text-purple-200">
            UniGuide
          </h1>

          <p className="text-sm text-gray-500 dark:text-gray-300 mt-2">
            Your one-stop student support portal
          </p>
        </div>

        <form onSubmit={handleLogin} className="space-y-5">
          <div>
            <label className="block text-sm font-semibold mb-2 text-[#35204D] dark:text-purple-200">
              Login As
            </label>

            <select
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full border border-[#DDD5E5] dark:border-slate-600 rounded-xl px-4 py-3 bg-white dark:bg-slate-700 text-gray-900 dark:text-white outline-none focus:ring-2 focus:ring-[#604477]"
            >
              <option value="student">Student</option>
              <option value="staff">Staff</option>
              <option value="admin">Administrator</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-semibold mb-2 text-[#35204D] dark:text-purple-200">
              Email / Roll Number
            </label>

            <input
              type="text"
              value={userId}
              onChange={(e) => setUserId(e.target.value)}
              placeholder="Enter your email or roll number"
              className="w-full border border-[#DDD5E5] dark:border-slate-600 rounded-xl px-4 py-3 bg-white dark:bg-slate-700 text-gray-900 dark:text-white placeholder:text-gray-400 dark:placeholder:text-gray-300 outline-none focus:ring-2 focus:ring-[#604477]"
            />
          </div>

          <div>
            <label className="block text-sm font-semibold mb-2 text-[#35204D] dark:text-purple-200">
              Password
            </label>

            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              className="w-full border border-[#DDD5E5] dark:border-slate-600 rounded-xl px-4 py-3 bg-white dark:bg-slate-700 text-gray-900 dark:text-white placeholder:text-gray-400 dark:placeholder:text-gray-300 outline-none focus:ring-2 focus:ring-[#604477]"
            />
          </div>

          <button
            type="submit"
            className="w-full bg-[#35204D] text-white py-3 rounded-xl font-semibold hover:bg-[#50346D] transition duration-200"
          >
            Login
          </button>
        </form>

        <p className="text-center text-xs text-gray-400 dark:text-gray-400 mt-7">
          University Student Support Portal
        </p>
      </div>
    </main>
  );
}
