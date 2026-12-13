"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { ApiError } from "../../../lib/api";
import { useSession } from "../../SessionProvider";
import ThemeToggle from "../../ThemeToggle";

type Category = { id: number; code: string; label: string; description: string | null; is_active: boolean; department?: { id: number; name: string } | null };
type Department = { id: number; name: string; is_active: boolean };
type Rule = { id: number; category_id: number; category_code: string; category_label: string; department_id: number; department_name: string; priority_policy: string; escalation_config: Record<string, unknown> | null; is_active: boolean };
const button = "bg-[#35204D] dark:bg-purple-700 text-white px-5 py-3 rounded-xl text-sm font-semibold hover:bg-[#50346D] transition disabled:opacity-50";
function friendly(error: unknown) { return error instanceof ApiError ? error.message : "The request failed."; }

export default function RoutingRules() {
  const { request, token } = useSession();
  const [rules, setRules] = useState<Rule[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [editing, setEditing] = useState<Rule | null>(null);
  const [categoryId, setCategoryId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [policy, setPolicy] = useState("NORMAL");
  const [showForm, setShowForm] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const load = useCallback(async () => {
    setBusy(true); setError("");
    try {
      const [ruleRows, categoryRows, departmentRows] = await Promise.all([
        request<Rule[]>("/api/admin/routing-rules?include_inactive=true"),
        request<Category[]>("/api/admin/categories?include_inactive=true"),
        request<Department[]>("/api/admin/departments?include_inactive=true"),
      ]);
      setRules(ruleRows); setCategories(categoryRows); setDepartments(departmentRows);
    } catch (cause) { setError(friendly(cause)); }
    finally { setBusy(false); }
  }, [request]);
  // This effect starts asynchronous API I/O; state is updated after the network response.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (token) void load(); }, [load, token]);
  function newRule() { setEditing(null); setCategoryId(categories.find((item) => item.is_active)?.id.toString() || ""); setDepartmentId(departments.find((item) => item.is_active)?.id.toString() || ""); setPolicy("NORMAL"); setShowForm(true); }
  function editRule(rule: Rule) { setEditing(rule); setCategoryId(String(rule.category_id)); setDepartmentId(String(rule.department_id)); setPolicy(rule.priority_policy); setShowForm(true); }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      if (editing) await request(`/api/admin/routing-rules/${editing.id}`, { method: "PATCH", body: JSON.stringify({ category_id: Number(categoryId), department_id: Number(departmentId), priority_policy: policy }) });
      else await request("/api/admin/routing-rules", { method: "POST", body: JSON.stringify({ category_id: Number(categoryId), department_id: Number(departmentId), priority_policy: policy, is_active: true }) });
      setShowForm(false); setNotice("Routing configuration saved."); await load();
    } catch (cause) { setError(friendly(cause)); }
    finally { setBusy(false); }
  }
  async function toggle(rule: Rule) {
    setBusy(true); setError(""); setNotice("");
    try { await request(`/api/admin/routing-rules/${rule.id}`, { method: "PATCH", body: JSON.stringify({ is_active: !rule.is_active }) }); setNotice("Routing rule status updated."); await load(); }
    catch (cause) { setError(friendly(cause)); }
    finally { setBusy(false); }
  }
  const activeCategoryIds = new Set(rules.filter((rule) => rule.is_active).map((rule) => rule.category_id));
  return <main className="min-h-screen bg-white dark:bg-slate-950 text-[#24202D] dark:text-white"><header className="border-b border-gray-100 dark:border-slate-700 bg-white dark:bg-slate-900 px-6 md:px-10 py-5 flex justify-between items-center gap-4"><div className="text-sm text-gray-600 dark:text-gray-300">Admin / Routing rules</div><div className="flex items-center gap-4"><span className="bg-[#F1F6D9] dark:bg-lime-950 text-[#414B20] dark:text-lime-300 rounded-xl px-4 py-2 text-xs font-bold">ADMIN CONSOLE</span><ThemeToggle /></div></header>
    <div className="max-w-6xl mx-auto px-6 py-10"><p className="text-xs font-bold tracking-wide text-[#655078] dark:text-purple-300 mb-3">SERVICE CONFIGURATION</p><h1 className="text-4xl md:text-5xl font-bold tracking-tight">Routing rules</h1><p className="text-gray-500 dark:text-gray-400 mt-3 mb-8">Database-backed category to department mappings. A ticket is only created after student confirmation.</p>
      {error && <p role="alert" className="mb-5 rounded-xl bg-red-50 dark:bg-red-950 text-red-700 dark:text-red-200 p-4">{error}</p>}{notice && <p role="status" className="mb-5 rounded-xl bg-green-50 dark:bg-green-950 text-green-800 dark:text-green-200 p-4">{notice}</p>}
      <div className="bg-[#F8F3FC] dark:bg-slate-900 border border-[#EEE4F5] dark:border-slate-700 rounded-2xl p-5 flex flex-wrap items-center gap-4 mb-6"><span className="bg-[#DDF477] dark:bg-lime-900 text-[#303A15] dark:text-lime-200 px-4 py-2 rounded-lg text-xs font-bold">POLICY</span><p className="text-sm font-semibold">These mappings do not make diagnoses. Wellbeing recommendations still require human review.</p></div>
      <section className="border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-900 rounded-2xl p-5 md:p-6 shadow-sm"><div className="flex justify-between items-center gap-3 mb-5 flex-wrap"><div><h2 className="text-xl font-bold">Configured category mappings</h2><p className="text-sm text-gray-500 mt-1">{categories.length} categories · {rules.filter((rule) => rule.is_active).length} active routes</p></div><button onClick={newRule} disabled={!categories.some((item) => item.is_active) || !departments.some((item) => item.is_active)} className={button}>+ New mapping</button></div>
        {busy && !rules.length ? <p className="p-6 text-sm text-gray-500">Loading routing configuration…</p> : <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left"><thead><tr className="bg-gray-50 dark:bg-slate-800 text-xs text-gray-500"><th className="p-3">CATEGORY</th><th className="p-3">DEPARTMENT</th><th className="p-3">PRIORITY POLICY</th><th className="p-3">STATUS</th><th className="p-3">ACTION</th></tr></thead><tbody>{rules.map((rule) => <tr key={rule.id} className="border-t border-gray-200 dark:border-slate-700 text-sm"><td className="p-4"><span className="font-bold">{rule.category_label}</span><span className="block text-xs text-gray-500 mt-1">{rule.category_code}</span></td><td className="p-4">{rule.department_name}</td><td className="p-4">{rule.priority_policy.replaceAll("_", " ")}</td><td className="p-4"><button disabled={busy} onClick={() => void toggle(rule)} className={`px-3 py-2 rounded-lg text-xs font-bold ${rule.is_active ? "bg-[#EAF5B9] dark:bg-lime-950 text-[#465522] dark:text-lime-300" : "bg-gray-100 dark:bg-slate-700 text-gray-500"}`}>{rule.is_active ? "Active" : "Inactive"}</button></td><td className="p-4"><button onClick={() => editRule(rule)} className="font-semibold text-[#50346D] dark:text-purple-300 hover:underline">Edit</button></td></tr>)}</tbody></table>{!rules.length && <p className="p-6 text-sm text-gray-500">No mappings configured yet.</p>}</div>}
      </section><section className="mt-6 border border-gray-200 dark:border-slate-700 rounded-2xl p-5"><h2 className="text-lg font-bold">All nine support categories</h2><div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 mt-4">{categories.map((category) => <div key={category.id} className="rounded-xl bg-gray-50 dark:bg-slate-900 p-4"><p className="font-semibold text-sm">{category.label}</p><p className="text-xs text-gray-500 mt-1">{category.code} · {category.is_active ? "active" : "inactive"}</p><p className="text-xs text-gray-600 dark:text-gray-300 mt-2">{rules.find((rule) => rule.category_id === category.id && rule.is_active)?.department_name || (activeCategoryIds.has(category.id) ? "Configured" : "No active route")}</p></div>)}</div></section>
    </div>
    {showForm && <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-5 z-50"><form onSubmit={save} className="bg-white dark:bg-slate-900 text-[#24202D] dark:text-white rounded-2xl p-6 w-full max-w-lg shadow-xl"><h2 className="text-2xl font-bold mb-6">{editing ? "Edit routing mapping" : "Create routing mapping"}</h2><label className="text-sm font-semibold">Support category<select required value={categoryId} onChange={(event) => setCategoryId(event.target.value)} disabled={!!editing} className="w-full border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 rounded-xl p-3 mt-2 mb-5">{categories.filter((item) => item.is_active).map((item) => <option value={item.id} key={item.id}>{item.code} · {item.label}{!editing && activeCategoryIds.has(item.id) ? " (replaces current active route)" : ""}</option>)}</select></label><label className="block text-sm font-semibold">Department<select required value={departmentId} onChange={(event) => setDepartmentId(event.target.value)} className="w-full border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 rounded-xl p-3 mt-2 mb-5">{departments.filter((item) => item.is_active).map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label><label className="block text-sm font-semibold">Priority and review policy<select value={policy} onChange={(event) => setPolicy(event.target.value)} className="w-full border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 rounded-xl p-3 mt-2 mb-7"><option value="NORMAL">Normal</option><option value="HIGH">High</option><option value="LOW">Low</option><option value="HUMAN_REVIEW">Human review required</option></select></label><div className="flex justify-end gap-3"><button type="button" onClick={() => setShowForm(false)} className="px-5 py-3 rounded-xl border border-gray-200 dark:border-slate-600 text-sm font-semibold">Cancel</button><button disabled={busy || !categoryId || !departmentId} className={button}>Save mapping</button></div></form></div>}
  </main>;
}
