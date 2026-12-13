"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ApiError } from "../../../lib/api";
import { useSession } from "../../SessionProvider";
import ThemeToggle from "../../ThemeToggle";

type Tab = "users" | "staff" | "departments" | "categories" | "tickets" | "feedback";
type UserRow = { id: string; email: string; full_name: string; university_identifier: string | null; role: string; is_active: boolean; is_identity_verified: boolean };
type StaffRow = { staff_profile_id: number; user: UserRow; department_id: number; department_name: string; is_available: boolean };
type Department = { id: number; name: string; contact_details: string | null; office_hours: string | null; is_active: boolean };
type Category = { id: number; code: string; label: string; description: string | null; is_active: boolean; department?: { id: number; name: string } | null };
type TicketRow = { ticket_id: string; ticket_number: string; student_id: string; student_name: string; student_email: string; description: string; category: string; department_id: number | null; department_name: string | null; assigned_staff_id: number | null; priority: string; status: string; created_at: string | null };
type TicketEdit = { status: string; priority: string; assigned_staff_id: string; note: string };
type FeedbackRow = { id: number; ticket_id: string; ticket_number: string; student_name: string; rating: number; feedback_text: string | null; submitted_at: string | null };
const button = "bg-[#35204D] dark:bg-purple-700 text-white px-4 py-2.5 rounded-xl text-sm font-semibold disabled:opacity-50";
const input = "rounded-lg border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-2 text-sm";
const tabs: { id: Tab; label: string }[] = [{id:"users",label:"Users"},{id:"staff",label:"Staff"},{id:"departments",label:"Departments"},{id:"categories",label:"Categories"},{id:"tickets",label:"Tickets"},{id:"feedback",label:"Feedback"}];
function errorText(cause: unknown) { return cause instanceof ApiError ? cause.message : "The requested operation failed."; }
function queryUrl(path: string, search: string, offset: number) { const params = new URLSearchParams({offset:String(offset),limit:"50"}); if (search.trim()) params.set("q",search.trim()); return `${path}?${params.toString()}`; }

export default function AdminManagement() {
  const { request, token } = useSession();
  const [tab, setTab] = useState<Tab>("users");
  const [users, setUsers] = useState<UserRow[]>([]);
  const [staff, setStaff] = useState<StaffRow[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [tickets, setTickets] = useState<TicketRow[]>([]);
  const [feedback, setFeedback] = useState<FeedbackRow[]>([]);
  const [edits, setEdits] = useState<Record<string, TicketEdit>>({});
  const [search, setSearch] = useState("");
  const [activeSearch, setActiveSearch] = useState("");
  const [pageOffset, setPageOffset] = useState(0);
  const [pageTotal, setPageTotal] = useState(0);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [departmentForm, setDepartmentForm] = useState({name:"",contact_details:"",office_hours:""});
  const [categoryForm, setCategoryForm] = useState({code:"",label:"",description:""});

  const loadTab = useCallback(async (selected: Tab = tab, term = activeSearch, offset = pageOffset) => {
    setError("");
    try {
      if (selected === "users") {
        const result = await request<{items:UserRow[];total:number}>(queryUrl("/api/admin/users",term,offset)); setUsers(result.items); setPageTotal(result.total);
      } else if (selected === "staff") {
        const result = await request<{items:StaffRow[];total:number}>(queryUrl("/api/admin/staff",term,offset)); setStaff(result.items); setPageTotal(result.total);
        const teams = await request<Department[]>("/api/admin/departments?include_inactive=true"); setDepartments(teams);
      } else if (selected === "departments") {
        setDepartments(await request<Department[]>("/api/admin/departments?include_inactive=true"));
      } else if (selected === "categories") {
        setCategories(await request<Category[]>("/api/admin/categories?include_inactive=true"));
      } else if (selected === "tickets") {
        const params = new URLSearchParams({offset:String(offset),limit:"50"}); if (term.trim()) params.set("q",term.trim());
        const result = await request<{items:TicketRow[];total:number}>(`/api/admin/tickets?${params.toString()}`); setTickets(result.items); setPageTotal(result.total);
        const [people, teams] = await Promise.all([request<{items:StaffRow[]}>("/api/admin/staff?limit=100"),request<Department[]>("/api/admin/departments?include_inactive=true")]); setStaff(people.items); setDepartments(teams);
        setEdits((current) => Object.fromEntries(result.items.map((row) => [row.ticket_id,current[row.ticket_id] || {status:row.status,priority:row.priority,assigned_staff_id:row.assigned_staff_id === null ? "" : String(row.assigned_staff_id),note:""}])));
      } else {
        const result = await request<{items:FeedbackRow[];total:number}>(`/api/admin/feedback?offset=${offset}&limit=50`); setFeedback(result.items); setPageTotal(result.total);
      }
    } catch (cause) { setError(errorText(cause)); }
    finally { setBusy(false); }
  }, [activeSearch, pageOffset, request, tab]);
  // This effect starts asynchronous API I/O; state is updated after the network response.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (token) void loadTab(tab,activeSearch); }, [loadTab,tab,activeSearch,token]);
  function changeTab(next: Tab) { setBusy(true); setTab(next); setSearch(""); setActiveSearch(""); setPageOffset(0); setNotice(""); }
  function applySearch(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setBusy(true); setPageOffset(0); setActiveSearch(search); }
  async function updateUser(row: UserRow) {
    setError("");
    try { await request(`/api/admin/users/${row.id}`,{method:"PATCH",body:JSON.stringify({is_active:!row.is_active})}); setNotice(`${row.full_name}'s account is ${row.is_active ? "inactive" : "active"}.`); await loadTab("users"); }
    catch (cause) { setError(errorText(cause)); }
    finally { setBusy(false); }
  }
  async function updateStaff(row: StaffRow, departmentId: number, available: boolean) {
    setError(""); const params = new URLSearchParams({department_id:String(departmentId),is_available:String(available)});
    try { await request(`/api/admin/staff/${row.staff_profile_id}?${params.toString()}`,{method:"PATCH"}); setNotice(`Staff profile updated for ${row.user.full_name}.`); await loadTab("staff"); }
    catch (cause) { setError(errorText(cause)); }
    finally { setBusy(false); }
  }
  async function createDepartment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    try { await request("/api/admin/departments",{method:"POST",body:JSON.stringify(departmentForm)}); setDepartmentForm({name:"",contact_details:"",office_hours:""}); setNotice("Department created."); await loadTab("departments"); }
    catch (cause) { setError(errorText(cause)); }
    finally { setBusy(false); }
  }
  async function saveDepartment(row: Department) {
    setError("");
    try { await request(`/api/admin/departments/${row.id}`,{method:"PATCH",body:JSON.stringify({name:row.name,contact_details:row.contact_details,office_hours:row.office_hours,is_active:row.is_active})}); setNotice(`Department ${row.name} updated.`); await loadTab("departments"); }
    catch (cause) { setError(errorText(cause)); }
    finally { setBusy(false); }
  }
  async function createCategory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    try { await request("/api/admin/categories",{method:"POST",body:JSON.stringify({...categoryForm,code:categoryForm.code.trim().toUpperCase()})}); setCategoryForm({code:"",label:"",description:""}); setNotice("Category created."); await loadTab("categories"); }
    catch (cause) { setError(errorText(cause)); }
    finally { setBusy(false); }
  }
  async function saveCategory(row: Category) {
    setError("");
    try { await request(`/api/admin/categories/${row.id}`,{method:"PATCH",body:JSON.stringify({label:row.label,description:row.description,is_active:row.is_active})}); setNotice(`Category ${row.code} updated.`); await loadTab("categories"); }
    catch (cause) { setError(errorText(cause)); }
    finally { setBusy(false); }
  }
  function patchEdit(id: string, values: Partial<TicketEdit>) { setEdits((current) => ({...current,[id]:{...(current[id] || {status:"",priority:"",assigned_staff_id:"",note:""}),...values}})); }
  async function saveTicket(row: TicketRow) {
    const value = edits[row.ticket_id]; if (!value) return;
    setBusy(true); setError("");
    const payload: { status: string; priority: string; note: string | null; assigned_staff_id?: number | null } = {
      status: value.status,
      priority: value.priority,
      note: value.note.trim() || null,
    };
    const originalAssignment = row.assigned_staff_id === null ? "" : String(row.assigned_staff_id);
    if (value.assigned_staff_id !== originalAssignment) {
      payload.assigned_staff_id = value.assigned_staff_id ? Number(value.assigned_staff_id) : null;
    }
    try {
      await request(`/api/admin/tickets/${row.ticket_id}`,{method:"PATCH",body:JSON.stringify(payload)});
      setNotice(`${row.ticket_number} updated.`); await loadTab("tickets");
    } catch (cause) { setError(errorText(cause)); }
    finally { setBusy(false); }
  }
  function updateRow<K extends keyof Department>(id:number,key:K,value:Department[K]) { setDepartments((rows)=>rows.map((row)=>row.id===id?{...row,[key]:value}:row)); }
  function updateCategory<K extends keyof Category>(id:number,key:K,value:Category[K]) { setCategories((rows)=>rows.map((row)=>row.id===id?{...row,[key]:value}:row)); }
  const allowed: Record<string,string[]> = {SUBMITTED:["IN_PROGRESS","REJECTED"],IN_PROGRESS:["WAITING_FOR_STUDENT","RESOLVED","REJECTED"],WAITING_FOR_STUDENT:["IN_PROGRESS","RESOLVED","REJECTED"],RESOLVED:[],REJECTED:[]};
  const card = "border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-900 rounded-2xl p-5";

  return <main className="min-h-screen bg-white dark:bg-slate-950 text-[#24202D] dark:text-white"><header className="border-b border-gray-100 dark:border-slate-700 bg-white dark:bg-slate-900 px-6 md:px-10 py-5 flex justify-between items-center gap-4"><div className="text-sm text-gray-600 dark:text-gray-300">Admin / Management</div><div className="flex items-center gap-4"><Link href="/admin/analytics" className="text-sm font-semibold text-[#50346D] dark:text-purple-300">Analytics</Link><Link href="/admin/rules" className="text-sm font-semibold text-[#50346D] dark:text-purple-300">Routing rules</Link><ThemeToggle /></div></header>
    <div className="max-w-7xl mx-auto px-6 py-10"><p className="text-xs font-bold tracking-wide text-[#655078] dark:text-purple-300 mb-3">ADMINISTRATION</p><h1 className="text-4xl md:text-5xl font-bold">Service management</h1><p className="text-gray-500 dark:text-gray-400 mt-3 mb-7">Manage account access, staff assignments, support configuration, tickets and feedback.</p>
      {error && <p role="alert" className="mb-5 rounded-xl bg-red-50 dark:bg-red-950 text-red-700 dark:text-red-200 p-4">{error}</p>}{notice && <p role="status" className="mb-5 rounded-xl bg-green-50 dark:bg-green-950 text-green-800 dark:text-green-200 p-4">{notice}</p>}
      <div role="tablist" className="flex gap-2 overflow-x-auto pb-2 mb-5">{tabs.map((item)=><button key={item.id} role="tab" aria-selected={tab===item.id} onClick={()=>changeTab(item.id)} className={tab===item.id?button:"rounded-xl bg-gray-100 dark:bg-slate-800 px-4 py-2.5 text-sm font-semibold whitespace-nowrap"}>{item.label}</button>)}</div>
      {(tab === "users" || tab === "staff" || tab === "tickets") && <form onSubmit={applySearch} className="flex gap-3 mb-5"><input value={search} onChange={(event)=>setSearch(event.target.value)} placeholder={`Search ${tab}…`} className={`${input} flex-1 px-4`}/><button className={button}>Search</button></form>}
      {busy && <p role="status" className="text-sm text-gray-500 mb-4">Loading or saving…</p>}
      {tab === "users" && <section className={card}><div className="flex justify-between flex-wrap gap-3"><div><h2 className="text-xl font-bold">User accounts</h2><p className="text-sm text-gray-500 mt-1">Roles remain controlled by trusted provisioning. Student signup stays disabled pending verification.</p></div><span className="text-sm text-gray-500">{users.length} accounts</span></div><div className="overflow-x-auto mt-5"><table className="w-full min-w-[720px] text-sm text-left"><thead><tr className="text-xs text-gray-500"><th className="p-3">USER</th><th className="p-3">ROLE</th><th className="p-3">IDENTITY</th><th className="p-3">ACCESS</th><th className="p-3"></th></tr></thead><tbody>{users.map((row)=><tr key={row.id} className="border-t border-gray-200 dark:border-slate-700"><td className="p-3"><span className="font-semibold">{row.full_name}</span><span className="block text-xs text-gray-500">{row.email}</span></td><td className="p-3">{row.role}</td><td className="p-3">{row.role === "STUDENT" ? (row.is_identity_verified ? "Verified" : "Unverified") : row.university_identifier || "—"}</td><td className="p-3">{row.is_active ? "Active" : "Inactive"}</td><td className="p-3"><button disabled={busy} onClick={()=>void updateUser(row)} className="text-[#50346D] dark:text-purple-300 font-semibold">{row.is_active?"Deactivate":"Activate"}</button></td></tr>)}</tbody></table>{!users.length&&<p className="p-5 text-sm text-gray-500">No users found.</p>}</div></section>}
      {tab === "staff" && <section className={card}><h2 className="text-xl font-bold">Staff profiles</h2><p className="text-sm text-gray-500 mt-1">Set department scope and claim availability for provisioned staff.</p><div className="mt-5 space-y-3">{staff.map((row)=><article key={row.staff_profile_id} className="rounded-xl border border-gray-200 dark:border-slate-700 p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4"><div><p className="font-semibold">{row.user.full_name}</p><p className="text-xs text-gray-500">{row.user.email} · {row.user.is_active?"active account":"inactive account"}</p></div><div className="flex items-center gap-3 flex-wrap"><select aria-label={`Department for ${row.user.full_name}`} value={row.department_id} onChange={(event)=>void updateStaff(row,Number(event.target.value),row.is_available)} className={input}>{departments.map((dept)=><option disabled={!dept.is_active} key={dept.id} value={dept.id}>{dept.name}{dept.is_active?"":" (inactive)"}</option>)}</select><button disabled={busy} onClick={()=>void updateStaff(row,row.department_id,!row.is_available)} className={row.is_available?"rounded-lg bg-lime-100 dark:bg-lime-950 px-3 py-2 text-sm font-semibold":"rounded-lg bg-gray-100 dark:bg-slate-700 px-3 py-2 text-sm font-semibold"}>{row.is_available?"Available":"Unavailable"}</button></div></article>)}{!staff.length&&<p className="text-sm text-gray-500">No staff profiles found.</p>}</div></section>}
      {tab === "departments" && <div className="space-y-5"><form onSubmit={createDepartment} className={card}><h2 className="text-xl font-bold">Add department</h2><div className="grid grid-cols-1 md:grid-cols-3 gap-3 mt-4"><input required minLength={2} value={departmentForm.name} onChange={(event)=>setDepartmentForm({...departmentForm,name:event.target.value})} placeholder="Department name" className={input}/><input value={departmentForm.contact_details} onChange={(event)=>setDepartmentForm({...departmentForm,contact_details:event.target.value})} placeholder="Contact details" className={input}/><input value={departmentForm.office_hours} onChange={(event)=>setDepartmentForm({...departmentForm,office_hours:event.target.value})} placeholder="Office hours" className={input}/></div><button disabled={busy} className={`${button} mt-4`}>Create department</button></form><section className={card}><h2 className="text-xl font-bold">Departments</h2><div className="space-y-3 mt-4">{departments.map((row)=><article key={row.id} className="rounded-xl border border-gray-200 dark:border-slate-700 p-4"><div className="grid grid-cols-1 lg:grid-cols-[1fr_1fr_1fr_auto_auto] gap-3 items-center"><input value={row.name} onChange={(event)=>updateRow(row.id,"name",event.target.value)} aria-label="Department name" className={input}/><input value={row.contact_details||""} onChange={(event)=>updateRow(row.id,"contact_details",event.target.value)} placeholder="Contact" aria-label="Department contact" className={input}/><input value={row.office_hours||""} onChange={(event)=>updateRow(row.id,"office_hours",event.target.value)} placeholder="Office hours" aria-label="Department office hours" className={input}/><label className="text-sm flex items-center gap-2"><input type="checkbox" checked={row.is_active} onChange={(event)=>updateRow(row.id,"is_active",event.target.checked)}/>Active</label><button disabled={busy} onClick={()=>void saveDepartment(row)} className={button}>Save</button></div></article>)}</div></section></div>}
      {tab === "categories" && <div className="space-y-5"><form onSubmit={createCategory} className={card}><h2 className="text-xl font-bold">Add support category</h2><div className="grid grid-cols-1 md:grid-cols-3 gap-3 mt-4"><input required pattern="[A-Za-z][A-Za-z0-9_]{1,63}" value={categoryForm.code} onChange={(event)=>setCategoryForm({...categoryForm,code:event.target.value})} placeholder="CODE_FORMAT" className={input}/><input required minLength={2} value={categoryForm.label} onChange={(event)=>setCategoryForm({...categoryForm,label:event.target.value})} placeholder="Display label" className={input}/><input value={categoryForm.description} onChange={(event)=>setCategoryForm({...categoryForm,description:event.target.value})} placeholder="Description" className={input}/></div><button disabled={busy} className={`${button} mt-4`}>Create category</button></form><section className={card}><h2 className="text-xl font-bold">Categories and routing references</h2><div className="space-y-3 mt-4">{categories.map((row)=><article key={row.id} className="rounded-xl border border-gray-200 dark:border-slate-700 p-4"><div className="grid grid-cols-1 lg:grid-cols-[1fr_1fr_2fr_auto_auto] gap-3 items-center"><div><p className="text-xs font-bold text-gray-500">{row.code}</p><p className="text-xs text-gray-500 mt-1">{row.department?.name||"Department managed in Routing rules"}</p></div><input value={row.label} onChange={(event)=>updateCategory(row.id,"label",event.target.value)} aria-label="Category label" className={input}/><input value={row.description||""} onChange={(event)=>updateCategory(row.id,"description",event.target.value)} placeholder="Description" aria-label="Category description" className={input}/><label className="text-sm flex items-center gap-2"><input type="checkbox" checked={row.is_active} onChange={(event)=>updateCategory(row.id,"is_active",event.target.checked)}/>Active</label><button disabled={busy} onClick={()=>void saveCategory(row)} className={button}>Save</button></div></article>)}</div></section></div>}
      {tab === "tickets" && <section className={card}><h2 className="text-xl font-bold">All service tickets</h2><p className="text-sm text-gray-500 mt-1">Legal transitions are enforced by the API. A resolution note is required to resolve a ticket.</p><div className="space-y-4 mt-5">{tickets.map((row)=>{const edit=edits[row.ticket_id]||{status:row.status,priority:row.priority,assigned_staff_id:row.assigned_staff_id?String(row.assigned_staff_id):"",note:""}; const teamStaff=staff.filter((person)=>person.department_id===row.department_id&&person.is_available&&person.user.is_active); return <article key={row.ticket_id} className="rounded-xl border border-gray-200 dark:border-slate-700 p-4"><div className="flex justify-between gap-3 flex-wrap"><div><p className="font-bold">{row.ticket_number} · {row.category}</p><p className="text-xs text-gray-500 mt-1">{row.student_name} · {row.student_email} · {row.department_name||"No department"}</p><p className="text-sm mt-2 line-clamp-2">{row.description}</p></div><span className="text-xs text-gray-500">{row.status}</span></div><div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3 mt-4"><label className="text-xs text-gray-500">Status<select value={edit.status} onChange={(event)=>patchEdit(row.ticket_id,{status:event.target.value})} className={`${input} block w-full mt-1`}>{[row.status,...(allowed[row.status]||[])].filter((value,index,list)=>list.indexOf(value)===index).map((value)=><option key={value}>{value}</option>)}</select></label><label className="text-xs text-gray-500">Priority<select value={edit.priority} onChange={(event)=>patchEdit(row.ticket_id,{priority:event.target.value})} className={`${input} block w-full mt-1`}>{["LOW","NORMAL","HIGH","URGENT"].map((value)=><option key={value}>{value}</option>)}</select></label><label className="text-xs text-gray-500">Assigned staff<select value={edit.assigned_staff_id} onChange={(event)=>patchEdit(row.ticket_id,{assigned_staff_id:event.target.value})} className={`${input} block w-full mt-1`}><option value="">Unassigned</option>{row.assigned_staff_id !== null && !teamStaff.some((person)=>person.staff_profile_id===row.assigned_staff_id) && <option value={row.assigned_staff_id}>{staff.find((person)=>person.staff_profile_id===row.assigned_staff_id)?.user.full_name || "Unavailable staff"} (currently assigned)</option>}{teamStaff.map((person)=><option key={person.staff_profile_id} value={person.staff_profile_id}>{person.user.full_name}</option>)}</select></label><label className="text-xs text-gray-500">Resolution note{edit.status==="RESOLVED"&&row.status!=="RESOLVED"?" (required)":""}<input value={edit.note} onChange={(event)=>patchEdit(row.ticket_id,{note:event.target.value})} placeholder="Optional unless resolving" className={`${input} block w-full mt-1`}/></label></div><div className="flex justify-end mt-3"><button disabled={busy||(edit.status==="RESOLVED"&&row.status!=="RESOLVED"&&!edit.note.trim())} onClick={()=>void saveTicket(row)} className={button}>Save ticket changes</button></div></article>})}{!tickets.length&&<p className="text-sm text-gray-500">No tickets found.</p>}</div></section>}
      {tab === "feedback" && <section className={card}><h2 className="text-xl font-bold">Student feedback</h2><p className="text-sm text-gray-500 mt-1">Feedback linked to completed support tickets.</p><div className="overflow-x-auto mt-5"><table className="w-full min-w-[650px] text-left text-sm"><thead><tr className="text-xs text-gray-500"><th className="p-3">TICKET</th><th className="p-3">STUDENT</th><th className="p-3">RATING</th><th className="p-3">FEEDBACK</th><th className="p-3">SUBMITTED</th></tr></thead><tbody>{feedback.map((row)=><tr key={row.id} className="border-t border-gray-200 dark:border-slate-700"><td className="p-3 font-semibold">{row.ticket_number}</td><td className="p-3">{row.student_name}</td><td className="p-3">{row.rating}/5</td><td className="p-3 whitespace-pre-wrap">{row.feedback_text||"—"}</td><td className="p-3">{row.submitted_at?new Date(row.submitted_at).toLocaleString():"—"}</td></tr>)}</tbody></table>{!feedback.length&&<p className="p-5 text-sm text-gray-500">No feedback submitted yet.</p>}</div></section>}
      {["users","staff","tickets","feedback"].includes(tab) && pageTotal > 50 && <nav aria-label={`${tab} pages`} className="mt-5 flex justify-between items-center gap-3 rounded-xl border border-gray-200 dark:border-slate-700 p-4 text-sm"><button disabled={busy || pageOffset === 0} onClick={() => { setBusy(true); setPageOffset(Math.max(0,pageOffset-50)); }} className="font-semibold text-[#50346D] dark:text-purple-300 disabled:opacity-40">← Previous</button><span className="text-gray-500">Showing {pageOffset+1}–{Math.min(pageOffset+50,pageTotal)} of {pageTotal}</span><button disabled={busy || pageOffset+50 >= pageTotal} onClick={() => { setBusy(true); setPageOffset(pageOffset+50); }} className="font-semibold text-[#50346D] dark:text-purple-300 disabled:opacity-40">Next →</button></nav>}
    </div>
  </main>;
}
