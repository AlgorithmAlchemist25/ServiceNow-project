"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { ApiError } from "../../lib/api";
import { useSession } from "../SessionProvider";
import ThemeToggle from "../ThemeToggle";

type QueueItem = { ticket_id: string; ticket_number: string; student_id: string; student_name: string; student_email: string; description: string; category: string; category_label: string; department_id: number | null; department_name: string | null; assigned_staff_id: number | null; priority: string; status: string; ai_confidence: number | null; created_at: string | null };
type StaffProfile = { user: { full_name: string }; staff_profile_id: number; department: { id: number; name: string } | null; is_available: boolean };
type StaffDetail = { ticket_id: string; ticket_number: string; student: { student_id: string; name: string; email: string; university_identifier: string | null }; description: string; category: { category_id: number; code: string }; department: { department_id: number; name: string } | null; assigned_staff: { staff_profile_id: number; name: string } | null; priority: string; status: string; ai_confidence: number | null; created_at: string | null; history: { previous_state: string | null; new_state: string | null; note: string | null; is_internal: boolean; created_at: string | null }[]; messages: { message_id: number; sender_name: string; sender_role: string; message: string; is_internal: boolean; created_at: string | null }[]; attachments: { attachment_id: number; file_name: string; file_type: string; file_size: number }[] };
function err(error: unknown) { return error instanceof ApiError ? error.message : "The request failed. Try again."; }
function when(value?: string | null) { return value ? new Date(value).toLocaleString() : "Time unavailable"; }

export default function StaffDashboard() {
  const { user, token, request } = useSession();
  const [profile, setProfile] = useState<StaffProfile | null>(null);
  const [items, setItems] = useState<QueueItem[]>([]);
  const [total, setTotal] = useState(0);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [assignedFilter, setAssignedFilter] = useState("false");
  const [activeQuery, setActiveQuery] = useState("");
  const [activeStatus, setActiveStatus] = useState("");
  const [activePriority, setActivePriority] = useState("");
  const [activeAssigned, setActiveAssigned] = useState("false");
  const [queueOffset, setQueueOffset] = useState(0);
  const [ticket, setTicket] = useState<StaffDetail | null>(null);
  const [nextStatus, setNextStatus] = useState("");
  const [statusNote, setStatusNote] = useState("");
  const [messageText, setMessageText] = useState("");
  const [internal, setInternal] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadProfile = useCallback(async () => {
    try { setProfile(await request<StaffProfile>("/api/staff/me")); }
    catch (cause) { setError(err(cause)); }
  }, [request]);
  const loadQueue = useCallback(async () => {
    const params = new URLSearchParams({ offset: String(queueOffset), limit: "50" });
    if (activeQuery.trim()) params.set("q", activeQuery.trim());
    if (activeStatus) params.set("status", activeStatus);
    if (activePriority) params.set("priority", activePriority);
    if (activeAssigned) params.set("assigned", activeAssigned);
    try {
      const result = await request<{ items: QueueItem[]; total: number }>(`/api/staff/tickets?${params.toString()}`);
      setItems(result.items); setTotal(result.total);
    } catch (cause) { setError(err(cause)); }
  }, [activeAssigned, activePriority, activeQuery, activeStatus, queueOffset, request]);
  // These effects start asynchronous API calls after a session exists; updates follow the response.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (token) void loadProfile(); }, [loadProfile, token]);
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (token) void loadQueue(); }, [loadQueue, token]);

  async function openTicket(id: string) {
    setBusy(true); setError(""); setTicket(null);
    try { setTicket(await request<StaffDetail>(`/api/staff/tickets/${id}`)); }
    catch (cause) { setError(err(cause)); }
    finally { setBusy(false); }
  }
  async function claim(item: QueueItem) {
    setBusy(true); setError(""); setNotice("");
    try {
      await request(`/api/staff/tickets/${item.ticket_id}/claim`, { method: "POST" });
      setNotice(`${item.ticket_number} is now assigned to you.`);
      await loadQueue(); await openTicket(item.ticket_id);
    } catch (cause) { setError(err(cause)); }
    finally { setBusy(false); }
  }
  async function updateStatus(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!ticket || !nextStatus) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await request(`/api/staff/tickets/${ticket.ticket_id}/status`, { method: "PATCH", body: JSON.stringify({ status: nextStatus, note: statusNote.trim() || null }) });
      setNotice("Ticket status updated."); setNextStatus(""); setStatusNote(""); await openTicket(ticket.ticket_id); await loadQueue();
    } catch (cause) { setError(err(cause)); }
    finally { setBusy(false); }
  }
  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!ticket || !messageText.trim()) return;
    setBusy(true); setError("");
    try {
      await request(`/api/staff/tickets/${ticket.ticket_id}/messages`, { method: "POST", body: JSON.stringify({ message: messageText.trim(), is_internal: internal }) });
      setMessageText(""); setNotice(internal ? "Internal note saved. Students cannot see it." : "Public reply sent to the student."); await openTicket(ticket.ticket_id);
    } catch (cause) { setError(err(cause)); }
    finally { setBusy(false); }
  }
  async function downloadAttachment(attachmentId: number) {
    if (!ticket) return;
    setBusy(true); setError("");
    try { const link = await request<{ download_url: string }>(`/api/staff/tickets/${ticket.ticket_id}/attachments/${attachmentId}/download`); window.open(link.download_url, "_blank", "noopener,noreferrer"); }
    catch (cause) { setError(err(cause)); }
    finally { setBusy(false); }
  }
  function applyFilters(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setQueueOffset(0); setBusy(true); setActiveQuery(query); setActiveStatus(statusFilter); setActivePriority(priorityFilter); setActiveAssigned(assignedFilter); setTicket(null); }
  const transitions: Record<string, string[]> = { SUBMITTED: ["IN_PROGRESS", "REJECTED"], IN_PROGRESS: ["WAITING_FOR_STUDENT", "RESOLVED", "REJECTED"], WAITING_FOR_STUDENT: ["IN_PROGRESS", "RESOLVED", "REJECTED"] };

  return <main className="min-h-screen bg-white dark:bg-slate-950 text-[#24202D] dark:text-slate-100">
    <header className="border-b border-gray-100 dark:border-slate-700 px-6 md:px-10 py-5 flex justify-between items-center gap-4"><div><p className="text-sm text-gray-600 dark:text-gray-300">Staff / Ticket queue</p><p className="text-xs text-gray-500 mt-1">{profile?.department?.name || "Department unavailable"} · {profile?.is_available ? "Available" : "Unavailable"}</p></div><div className="flex items-center gap-4"><span className="bg-[#F1F6D9] dark:bg-lime-950 text-[#414B20] dark:text-lime-200 rounded-xl px-4 py-3 text-xs font-bold">STAFF PORTAL</span><ThemeToggle /></div></header>
    <div className="max-w-7xl mx-auto px-6 py-10"><p className="text-xs font-bold tracking-wide text-[#655078] dark:text-purple-300 mb-3">{user?.full_name}</p><h1 className="text-4xl md:text-5xl font-bold">Support ticket queue</h1><p className="text-gray-500 dark:text-gray-400 mt-3 mb-8">Tickets are restricted to your department. Claim an available ticket before opening its full details.</p>
      {error && <p role="alert" className="mb-5 rounded-xl bg-red-50 dark:bg-red-950 border border-red-200 dark:border-red-900 text-red-700 dark:text-red-200 p-4">{error}</p>}{notice && <p role="status" className="mb-5 rounded-xl bg-green-50 dark:bg-green-950 border border-green-200 dark:border-green-900 text-green-800 dark:text-green-200 p-4">{notice}</p>}
      <form onSubmit={applyFilters} className="flex flex-wrap gap-3 mb-6"><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search reference, student, or concern" className="min-w-56 flex-1 rounded-xl border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-4 py-3"/><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-xl border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-4 py-3"><option value="">All statuses</option>{["SUBMITTED", "IN_PROGRESS", "WAITING_FOR_STUDENT", "RESOLVED", "REJECTED"].map((value) => <option key={value}>{value}</option>)}</select><select value={priorityFilter} onChange={(event) => setPriorityFilter(event.target.value)} className="rounded-xl border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-4 py-3"><option value="">All priorities</option>{["LOW","NORMAL","HIGH","URGENT"].map((value)=><option key={value}>{value}</option>)}</select><select value={assignedFilter} onChange={(event) => setAssignedFilter(event.target.value)} className="rounded-xl border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-4 py-3"><option value="false">Available to claim</option><option value="true">Assigned to me</option></select><button className="bg-[#35204D] text-white px-5 py-3 rounded-xl font-semibold">Apply filters</button></form>
      <div className="grid grid-cols-1 xl:grid-cols-[1.05fr_1.4fr] gap-5 items-start"><section className="border border-gray-200 dark:border-slate-700 rounded-2xl bg-white dark:bg-slate-900 overflow-hidden"><div className="p-5 border-b border-gray-200 dark:border-slate-700 flex justify-between"><h2 className="font-bold">Tickets</h2><span className="text-sm text-gray-500">{total} results</span></div>{items.length ? <><div className="divide-y divide-gray-200 dark:divide-slate-700">{items.map((item) => <article key={item.ticket_id} className="p-5"><div className="flex justify-between gap-3"><div><p className="font-bold">{item.ticket_number} · {item.category_label}</p><p className="text-xs text-gray-500 mt-1">{item.student_name} · {item.department_name}</p></div><span className="text-xs font-semibold rounded-lg bg-gray-100 dark:bg-slate-800 px-2 py-1 h-fit">{item.status.replaceAll("_", " ")}</span></div><p className="text-sm text-gray-600 dark:text-gray-300 mt-3 line-clamp-3">{item.description}</p><div className="flex justify-between items-center mt-4"><span className="text-xs text-gray-500">{item.priority} · {when(item.created_at)}</span>{item.assigned_staff_id === null ? <button disabled={busy || !profile?.is_available} onClick={() => void claim(item)} className="text-sm text-[#50346D] dark:text-purple-300 font-bold disabled:opacity-50">Claim</button> : <button disabled={busy} onClick={() => void openTicket(item.ticket_id)} className="text-sm text-[#50346D] dark:text-purple-300 font-bold">Open</button>}</div></article>)}</div><div className="flex justify-between items-center gap-3 p-4 text-sm"><button disabled={queueOffset===0||busy} onClick={()=>{setBusy(true);setQueueOffset(Math.max(0,queueOffset-50));}} className="font-semibold text-[#50346D] disabled:opacity-40">← Previous</button><span className="text-gray-500">Page {Math.floor(queueOffset/50)+1} of {Math.max(1,Math.ceil(total/50))}</span><button disabled={queueOffset+50>=total||busy} onClick={()=>{setBusy(true);setQueueOffset(queueOffset+50);}} className="font-semibold text-[#50346D] disabled:opacity-40">Next →</button></div></> : <div className="p-8 text-sm text-gray-500">No tickets match these filters.</div>}</section>
      {ticket ? <section className="space-y-5">
        <article className={"border border-gray-200 dark:border-slate-700 rounded-2xl p-6 bg-white dark:bg-slate-900"}><button onClick={() => setTicket(null)} className="text-sm font-semibold text-[#50346D] dark:text-purple-300">← Close details</button><div className="flex justify-between gap-4 flex-wrap mt-5"><div><p className="text-xs text-gray-500">{ticket.ticket_number}</p><h2 className="text-2xl font-bold mt-1">{ticket.category.code}</h2><p className="text-sm text-gray-500 mt-1">{ticket.department?.name} · {ticket.priority} · {ticket.status.replaceAll("_", " ")}</p></div><span className="text-xs text-gray-500">{when(ticket.created_at)}</span></div><div className="mt-5 rounded-xl bg-[#F8F3FC] dark:bg-slate-800 p-4"><p className="text-sm font-semibold">{ticket.student.name}</p><p className="text-sm text-gray-600 dark:text-gray-300">{ticket.student.email} · {ticket.student.university_identifier || "No university ID"}</p></div><p className="mt-5 whitespace-pre-wrap">{ticket.description}</p><h3 className="font-bold mt-7 mb-3">Internal ticket history</h3><ol className="space-y-3">{ticket.history.map((entry, index) => <li key={`${entry.created_at}-${index}`} className="border-l-2 border-[#DDF477] pl-4"><p className="text-sm font-semibold">{entry.previous_state || "Created"} → {entry.new_state || "Updated"}</p><p className="text-sm text-gray-600 dark:text-gray-300 mt-1">{entry.note || "No note"}</p><p className="text-xs text-gray-500 mt-1">{when(entry.created_at)}</p></li>)}</ol>{ticket.attachments.length > 0 && <><h3 className="font-bold mt-7 mb-3">Private attachments</h3>{ticket.attachments.map((attachment) => <div key={attachment.attachment_id} className="flex justify-between py-2 text-sm"><span>{attachment.file_name} · {(attachment.file_size / 1024).toFixed(0)} KB</span><button onClick={() => void downloadAttachment(attachment.attachment_id)} className="font-semibold text-[#50346D] dark:text-purple-300">Secure download</button></div>)}</>}</article>
        <section className="border border-gray-200 dark:border-slate-700 rounded-2xl p-6 bg-white dark:bg-slate-900"><h3 className="text-xl font-bold">Update ticket</h3>{(transitions[ticket.status] || []).length ? <form onSubmit={updateStatus} className="mt-4 space-y-3"><label className="block text-sm font-semibold">New status <select required value={nextStatus} onChange={(event) => setNextStatus(event.target.value)} className="ml-3 rounded-lg border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-2"><option value="">Choose…</option>{transitions[ticket.status].map((value) => <option key={value}>{value}</option>)}</select></label><textarea value={statusNote} onChange={(event) => setStatusNote(event.target.value)} placeholder={nextStatus === "RESOLVED" ? "Required resolution note" : "Optional internal note"} className="w-full rounded-xl border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-3"/><button disabled={busy || !nextStatus || (nextStatus === "RESOLVED" && !statusNote.trim())} className="bg-[#35204D] text-white px-5 py-3 rounded-xl font-semibold">Save status</button></form> : <p className="text-sm text-gray-500 mt-3">This ticket is in a terminal state.</p>}</section>
        <section className="border border-gray-200 dark:border-slate-700 rounded-2xl p-6 bg-white dark:bg-slate-900"><div className="flex justify-between gap-3 flex-wrap"><h3 className="text-xl font-bold">Messages and staff notes</h3><span className="text-xs rounded-lg bg-amber-50 dark:bg-amber-950 text-amber-800 dark:text-amber-200 px-3 py-2">Internal notes are hidden from students</span></div><div className="space-y-3 my-5">{ticket.messages.map((item) => <article key={item.message_id} className={`rounded-xl p-4 ${item.is_internal ? "bg-amber-50 dark:bg-amber-950" : "bg-[#F8F3FC] dark:bg-slate-800"}`}><div className="flex justify-between gap-3 text-xs text-gray-500"><span>{item.sender_name} · {item.sender_role} · {item.is_internal ? "INTERNAL NOTE" : "PUBLIC REPLY"}</span><time>{when(item.created_at)}</time></div><p className="mt-2 whitespace-pre-wrap text-sm">{item.message}</p></article>)}</div><form onSubmit={sendMessage} className="space-y-3"><label className="block text-sm font-semibold">Message visibility <select value={internal ? "internal" : "public"} onChange={(event) => setInternal(event.target.value === "internal")} className="ml-3 rounded-lg border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-2"><option value="internal">Internal staff note</option><option value="public">Public reply to student</option></select></label><textarea required maxLength={5000} value={messageText} onChange={(event) => setMessageText(event.target.value)} placeholder={internal ? "Write a note for authorized staff" : "Write a reply visible to the student"} className="w-full rounded-xl border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-3"/><button disabled={busy || !messageText.trim()} className="bg-[#35204D] text-white px-5 py-3 rounded-xl font-semibold">{internal ? "Save internal note" : "Send public reply"}</button></form></section>
      </section> : <section className="border border-dashed border-gray-300 dark:border-slate-700 rounded-2xl p-8 text-sm text-gray-500">Select a ticket to view details. Claim an available item to access its full record.</section>}</div>
    </div>
  </main>;
}
