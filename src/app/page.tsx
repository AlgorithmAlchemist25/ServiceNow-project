"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import ThemeToggle from "./ThemeToggle";
import { ApiError, apiRequest } from "../lib/api";
import { AuthUser, useSession } from "./SessionProvider";

 type LoginResponse = { access_token: string; expires_in: number; user: AuthUser };

export default function LoginPage() {
  const router = useRouter();
  const { setSession } = useSession();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (!identifier.trim() || !password) {
      setError("Enter your email or university ID and password.");
      return;
    }
    setBusy(true);
    try {
      const response = await apiRequest<LoginResponse>("/api/auth/login", null, {
        method: "POST",
        body: JSON.stringify({ identifier: identifier.trim(), password }),
      });
      const profile = await apiRequest<AuthUser>("/api/auth/me", response.access_token);
      setSession(response.access_token, profile, response.expires_in);
      router.replace(profile.role === "STUDENT" ? "/student" : profile.role === "STAFF" ? "/staff" : "/admin/analytics");
    } catch (cause) {
      const status = cause instanceof ApiError ? cause.status : 0;
      setError(status === 401 ? "The credentials could not be verified." : cause instanceof Error ? cause.message : "Sign in failed. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#F8F6FA] dark:bg-slate-950 flex items-center justify-center p-5 transition-colors duration-300 relative">
      <div className="absolute top-5 right-5"><ThemeToggle /></div>
      <div className="w-full max-w-md bg-white dark:bg-slate-800 rounded-3xl shadow-lg border border-[#EAE5EF] dark:border-slate-700 p-8 transition-colors duration-300">
        <div className="text-center mb-8">
          <div className="w-14 h-14 rounded-2xl bg-[#35204D] text-white flex items-center justify-center text-2xl font-bold mx-auto mb-4">U</div>
          <h1 className="text-3xl font-bold text-[#35204D] dark:text-purple-200">UniGuide</h1>
          <p className="text-sm text-gray-500 dark:text-gray-300 mt-2">Your one-stop student support portal</p>
        </div>
        <form onSubmit={handleLogin} className="space-y-5">
          <div>
            <label htmlFor="identifier" className="block text-sm font-semibold mb-2 text-[#35204D] dark:text-purple-200">University email or ID</label>
            <input id="identifier" autoComplete="username" required value={identifier} onChange={(event) => setIdentifier(event.target.value)} placeholder="Enter your email or university ID" className="w-full border border-[#DDD5E5] dark:border-slate-600 rounded-xl px-4 py-3 bg-white dark:bg-slate-700 text-gray-900 dark:text-white placeholder:text-gray-400 outline-none focus:ring-2 focus:ring-[#604477]" />
          </div>
          <div>
            <label htmlFor="password" className="block text-sm font-semibold mb-2 text-[#35204D] dark:text-purple-200">Password</label>
            <input id="password" type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" className="w-full border border-[#DDD5E5] dark:border-slate-600 rounded-xl px-4 py-3 bg-white dark:bg-slate-700 text-gray-900 dark:text-white placeholder:text-gray-400 outline-none focus:ring-2 focus:ring-[#604477]" />
          </div>
          {error && <p role="alert" className="rounded-xl bg-red-50 dark:bg-red-950 border border-red-200 dark:border-red-900 text-red-700 dark:text-red-200 text-sm p-3">{error}</p>}
          <button type="submit" disabled={busy} className="w-full bg-[#35204D] text-white py-3 rounded-xl font-semibold hover:bg-[#50346D] transition duration-200 disabled:opacity-60">{busy ? "Signing in…" : "Sign in"}</button>
        </form>
        <div className="mt-6 rounded-xl bg-[#F8F3FC] dark:bg-slate-700 p-4 text-sm text-gray-600 dark:text-gray-200">
          <p className="font-semibold text-[#35204D] dark:text-purple-200">Student registration is temporarily unavailable.</p>
          <p className="mt-1">The university identity verification service must be configured before student accounts can be created.</p>
        </div>
        <p className="text-center text-xs text-gray-400 mt-6">University Student Support Portal</p>
      </div>
    </main>
  );
}
