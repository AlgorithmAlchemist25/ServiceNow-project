"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, apiRequest } from "../lib/api";

export type AuthUser = {
  id: string;
  email: string;
  full_name: string;
  university_identifier?: string | null;
  role: "STUDENT" | "STAFF" | "ADMIN";
  is_active: boolean;
  department_id?: number | null;
};

type SessionContextValue = {
  token: string | null;
  user: AuthUser | null;
  expiresAt: number | null;
  setSession: (token: string, user: AuthUser, expiresIn: number) => void;
  clearSession: () => void;
  request: <T>(path: string, init?: RequestInit) => Promise<T>;
};

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [expiresAt, setExpiresAt] = useState<number | null>(null);

  const clearSession = useCallback(() => {
    setToken(null);
    setUser(null);
    setExpiresAt(null);
  }, []);

  const setSession = useCallback((nextToken: string, nextUser: AuthUser, expiresIn: number) => {
    setToken(nextToken);
    setUser(nextUser);
    setExpiresAt(Date.now() + expiresIn * 1000);
  }, []);

  useEffect(() => {
    if (expiresAt === null) return;
    const remaining = expiresAt - Date.now();
    const timer = window.setTimeout(clearSession, Math.max(0, remaining));
    return () => window.clearTimeout(timer);
  }, [clearSession, expiresAt]);

  const request = useCallback(async <T,>(path: string, init: RequestInit = {}) => {
    if (!token || !expiresAt || Date.now() >= expiresAt) {
      clearSession();
      throw new ApiError("Your session has expired. Sign in again.", 401);
    }
    try {
      return await apiRequest<T>(path, token, init);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) clearSession();
      throw error;
    }
  }, [clearSession, expiresAt, token]);

  const value = useMemo(() => ({ token, user, expiresAt, setSession, clearSession, request }), [token, user, expiresAt, setSession, clearSession, request]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession must be used inside SessionProvider");
  return value;
}

export function RequireRole({ role, children }: { role: AuthUser["role"]; children: React.ReactNode }) {
  const { token, user } = useSession();
  const router = useRouter();
  useEffect(() => {
    if (!token || !user) router.replace("/");
    else if (user.role !== role) {
      const destination = user.role === "STUDENT" ? "/student" : user.role === "STAFF" ? "/staff" : "/admin/analytics";
      router.replace(destination);
    }
  }, [role, router, token, user]);

  if (!token || !user || user.role !== role) {
    return <main className="min-h-[50vh] flex items-center justify-center text-sm text-gray-500">Checking your session…</main>;
  }
  return children;
}

export function LogoutButton({ className = "" }: { className?: string }) {
  const { request, clearSession } = useSession();
  const router = useRouter();
  const logout = async () => {
    try { await request<void>("/api/auth/logout", { method: "POST" }); } catch { /* clear the local session even if the network is unavailable */ }
    clearSession();
    router.replace("/");
  };
  return <button type="button" onClick={logout} className={className}>Logout</button>;
}
