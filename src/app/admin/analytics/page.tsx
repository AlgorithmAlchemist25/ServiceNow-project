"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ApiError } from "../../../lib/api";
import { useSession } from "../../SessionProvider";
import ThemeToggle from "../../ThemeToggle";

type Analytics = { period_days: number; total_tickets: number; resolved_tickets: number; status_counts: Record<string, number>; category_counts: { code: string; label: string; count: number }[]; department_counts: { id: number; name: string; count: number }[]; median_resolution_hours: number | null };
export default function AdminAnalytics() {
  const { request, token } = useSession();
  const [days, setDays] = useState(28);
  const [data, setData] = useState<Analytics | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setError("");
    try { setData(await request<Analytics>(`/api/admin/analytics?days=${days}`)); }
    catch (cause) { setError(cause instanceof ApiError ? cause.message : "Analytics could not be loaded."); }
    finally { setBusy(false); }
  }, [days, request]);
  // This effect starts asynchronous API I/O; state is updated after the network response.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (token) void load(); }, [load, token]);
  const maxCategory = Math.max(1, ...(data?.category_counts.map((row) => row.count) || [1]));
  const maxDepartment = Math.max(1, ...(data?.department_counts.map((row) => row.count) || [1]));
  const card = "bg-white dark:bg-slate-900 rounded-2xl border border-[#EAE5EF] dark:border-slate-700 p-6 shadow-sm";
  return <main className="min-h-screen bg-white dark:bg-slate-950 text-[#24202D] dark:text-white">
    <header className="border-b border-gray-100 dark:border-slate-700 px-6 md:px-10 py-5 flex justify-between items-center gap-4"><div className="text-sm text-gray-600 dark:text-gray-300">Admin / Service analytics</div><div className="flex items-center gap-4"><span className="bg-[#F1F6D9] dark:bg-lime-950 text-[#414B20] dark:text-lime-300 rounded-xl px-4 py-2 text-xs font-bold">ADMIN CONSOLE</span><ThemeToggle /></div></header>
    <div className="max-w-7xl mx-auto px-6 py-10"><div className="flex justify-between items-end gap-4 flex-wrap"><div><p className="text-xs font-bold tracking-wide text-[#655078] dark:text-purple-300 mb-3">SERVICE OPERATIONS</p><h1 className="text-4xl md:text-5xl font-bold tracking-tight">Support analytics</h1><p className="text-gray-500 dark:text-gray-400 mt-3">Live aggregate ticket data from the backend.</p></div><label className="text-sm font-semibold">Reporting period <select value={days} onChange={(event) => { setBusy(true); setDays(Number(event.target.value)); }} className="ml-2 border border-gray-200 dark:border-slate-700 rounded-xl p-3 bg-white dark:bg-slate-900">{[7,28,90,180,365].map((value) => <option value={value} key={value}>{value} days</option>)}</select></label></div>
      <div className="flex flex-wrap gap-3 mt-6 mb-7"><Link className="rounded-xl bg-[#35204D] text-white px-4 py-3 text-sm font-semibold" href="/admin/manage">Manage users, teams and tickets →</Link><Link className="rounded-xl bg-[#F1F6D9] dark:bg-lime-950 px-4 py-3 text-sm font-semibold" href="/admin/rules">Configure routing →</Link></div>
      {error && <p role="alert" className="mb-5 rounded-xl bg-red-50 dark:bg-red-950 text-red-700 dark:text-red-200 p-4">{error}</p>}
      {busy && !data ? <p className="py-16 text-center text-gray-500">Loading aggregate analytics…</p> : data && <>
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5"><article className={card}><p className="text-sm text-gray-500">Requests in period</p><p className="text-4xl font-bold mt-3">{data.total_tickets}</p><p className="text-xs text-gray-500 mt-2">Last {data.period_days} days</p></article><article className={card}><p className="text-sm text-gray-500">Resolved</p><p className="text-4xl font-bold mt-3">{data.resolved_tickets}</p><p className="text-xs text-gray-500 mt-2">{data.total_tickets ? Math.round(data.resolved_tickets / data.total_tickets * 100) : 0}% of requests created in period</p></article><article className={card}><p className="text-sm text-gray-500">Open requests</p><p className="text-4xl font-bold mt-3">{Math.max(0, data.total_tickets - (data.status_counts.RESOLVED || 0) - (data.status_counts.REJECTED || 0))}</p><p className="text-xs text-gray-500 mt-2">Not in a terminal state</p></article><article className={card}><p className="text-sm text-gray-500">Median resolution time</p><p className="text-4xl font-bold mt-3">{data.median_resolution_hours === null ? "—" : data.median_resolution_hours < 48 ? `${data.median_resolution_hours.toFixed(1)} h` : `${(data.median_resolution_hours / 24).toFixed(1)} d`}</p><p className="text-xs text-gray-500 mt-2">Based on resolved tickets</p></article></div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mt-5"><section className={card}><h2 className="text-xl font-bold">Requests by status</h2><p className="text-sm text-gray-500 mt-1 mb-6">{data.period_days}-day aggregate</p><div className="space-y-4">{Object.entries(data.status_counts).length ? Object.entries(data.status_counts).map(([status,count]) => <div key={status}><div className="flex justify-between text-sm mb-2"><span>{status.replaceAll("_"," ")}</span><span className="text-gray-500">{count}</span></div><div className="h-3 rounded-full bg-[#F0ECF3] dark:bg-slate-700"><div className="h-3 rounded-full bg-[#604477] dark:bg-purple-400" style={{width:`${Math.min(100, data.total_tickets ? count / data.total_tickets * 100 : 0)}%`}} /></div></div>) : <p className="text-sm text-gray-500">No tickets recorded in this period.</p>}</div></section>
          <section className={card}><h2 className="text-xl font-bold">Requests by category</h2><p className="text-sm text-gray-500 mt-1 mb-6">Configured support categories</p><div className="space-y-4">{data.category_counts.length ? data.category_counts.map((row) => <div key={row.code}><div className="flex justify-between text-sm mb-2"><span>{row.label}</span><span className="text-gray-500">{row.count}</span></div><div className="h-3 rounded-full bg-[#F0ECF3] dark:bg-slate-700"><div className="h-3 rounded-full bg-[#604477] dark:bg-purple-400" style={{width:`${row.count / maxCategory * 100}%`}} /></div></div>) : <p className="text-sm text-gray-500">No tickets recorded in this period.</p>}</div></section>
          <section className={`${card} lg:col-span-2`}><h2 className="text-xl font-bold">Requests by department</h2><p className="text-sm text-gray-500 mt-1 mb-6">Current configured team names</p><div className="grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-4">{data.department_counts.length ? data.department_counts.map((row) => <div key={row.id}><div className="flex justify-between text-sm mb-2"><span>{row.name}</span><span className="text-gray-500">{row.count}</span></div><div className="h-3 rounded-full bg-[#F0ECF3] dark:bg-slate-700"><div className="h-3 rounded-full bg-[#604477] dark:bg-purple-400" style={{width:`${row.count / maxDepartment * 100}%`}} /></div></div>) : <p className="text-sm text-gray-500">No department-routed tickets in this period.</p>}</div></section></div>
        <p className="text-xs text-gray-400 text-center mt-8">Analytics show aggregates only. Individual ticket records are restricted to authorized roles.</p>
      </>}
    </div>
  </main>;
}
