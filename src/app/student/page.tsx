"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "../../lib/api";
import { useSession } from "../SessionProvider";
import ThemeToggle from "../ThemeToggle";

type Recommendation = { category: string; category_label?: string; department?: string; department_id: number; confidence: number; explanation: string; human_review_required?: boolean };
type Analysis = { status: string; concerns: Recommendation[]; needs_clarification: boolean; clarification_question?: string | null; human_confirmation_required: boolean; human_review_required: boolean; message: string };
type StudentTicket = { ticket_id: string; ticket_number: string; description: string; category: string; category_label: string; department: string | null; priority: string; status: string; created_at: string | null };
type TicketDetail = { ticket_id: string; ticket_number: string; description: string; original_concern: string; clarification_answer: string | null; linked_tickets: { ticket_id: string; ticket_number: string; status: string }[]; category: string; category_label: string; department: string | null; priority: string; status: string; ai_confidence: number | null; created_at: string | null; history: { previous_state: string | null; new_state: string | null; note: string | null; created_at: string | null }[]; attachments?: { attachment_id: number; file_name: string; file_type: string; file_size: number; created_at: string | null }[] };
type PublicMessage = { message_id: number; sender_name: string; sender_role: string; message: string; created_at: string | null };
type FeedbackState = { submitted: boolean; feedback: { rating: number; feedback_text: string | null } | null };

const panel = "border border-gray-200 dark:border-slate-700 rounded-2xl p-6 bg-white dark:bg-slate-900";
const button = "bg-[#35204D] text-white px-5 py-3 rounded-xl font-semibold hover:bg-[#50346D] transition disabled:opacity-50";
const subtle = "bg-gray-100 dark:bg-slate-800 text-gray-700 dark:text-gray-200 px-4 py-2 rounded-lg text-sm font-semibold";
function friendlyError(error: unknown) { return error instanceof ApiError ? error.message : "The request failed. Try again."; }
function dateLabel(value?: string | null) { return value ? new Date(value).toLocaleString() : "Time unavailable"; }

export default function StudentPortal() {
  const { user, token, request } = useSession();
  const [view, setView] = useState<"new" | "requests">("new");
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [concern, setConcern] = useState("");
  const [clarification, setClarification] = useState("");
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [tickets, setTickets] = useState<StudentTicket[]>([]);
  const [ticketOffset, setTicketOffset] = useState(0);
  const [ticketTotal, setTicketTotal] = useState(0);
  const [selected, setSelected] = useState<TicketDetail | null>(null);
  const [messages, setMessages] = useState<PublicMessage[]>([]);
  const [feedback, setFeedback] = useState<FeedbackState | null>(null);
  const [messageText, setMessageText] = useState("");
  const [feedbackText, setFeedbackText] = useState("");
  const [rating, setRating] = useState(5);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const submissionKey = useRef<string | null>(null);
  const canCreate = analysis && ["SINGLE_CONCERN", "MULTI_CONCERN"].includes(analysis.status) && analysis.concerns.length > 0;

  const loadTickets = useCallback(async (offset = 0) => {
    try {
      const result = await request<{ tickets: StudentTicket[]; total_tickets: number }>(`/api/tickets/my?offset=${offset}&limit=50`);
      setTickets(result.tickets); setTicketTotal(result.total_tickets); setTicketOffset(offset);
    } catch (cause) { setError(friendlyError(cause)); }
  }, [request]);
  // This effect starts asynchronous API I/O; state is updated after the network response.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (token) void loadTickets(); }, [loadTickets, token]);

  async function analyze(answer?: string) {
    setBusy(true); setError(""); setNotice(""); setAnalysis(null); setConfirmed(false);
    try {
      const result = await request<Analysis>("/api/concerns/analyze", { method: "POST", body: JSON.stringify({ concern: concern.trim(), clarification_answer: answer?.trim() || null }) });
      setAnalysis(result);
      setStep(result.needs_clarification || result.status === "NEEDS_CLARIFICATION" ? 2 : 3);
    } catch (cause) { setError(friendlyError(cause)); }
    finally { setBusy(false); }
  }

  async function createTicket() {
    if (!analysis || !canCreate || !confirmed) return;
    setBusy(true); setError(""); setNotice("");
    submissionKey.current ??= crypto.randomUUID();
    const confirmedRoutes = analysis.concerns.map((item) => ({ category: item.category, department_id: item.department_id }));
    try {
      const result = await request<{ tickets: { ticket_id: string; ticket_number: string }[]; message: string }>("/api/tickets/", {
        method: "POST",
        headers: { "Idempotency-Key": submissionKey.current },
        body: JSON.stringify({ concern: concern.trim(), clarification_answer: clarification.trim() || null, confirmed_routes: confirmedRoutes, confirmed: true }),
      });
      setNotice(result.message || "Your confirmed request was submitted.");
      setView("requests");
      setSelected(null);
      await loadTickets();
    } catch (cause) { setError(friendlyError(cause)); }
    finally { setBusy(false); }
  }

  async function openTicket(ticketId: string) {
    setBusy(true); setError(""); setSelected(null); setMessages([]); setFeedback(null);
    try {
      const [detail, publicMessages, feedbackState] = await Promise.all([
        request<TicketDetail>(`/api/tickets/${ticketId}`),
        request<{ messages: PublicMessage[] }>(`/api/tickets/${ticketId}/messages`),
        request<FeedbackState>(`/api/tickets/${ticketId}/feedback`),
      ]);
      setSelected(detail); setMessages(publicMessages.messages); setFeedback(feedbackState);
    } catch (cause) { setError(friendlyError(cause)); }
    finally { setBusy(false); }
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!selected || !messageText.trim()) return;
    setBusy(true); setError("");
    try {
      await request(`/api/tickets/${selected.ticket_id}/messages`, { method: "POST", body: JSON.stringify({ message: messageText.trim() }) });
      setMessageText("");
      const result = await request<{ messages: PublicMessage[] }>(`/api/tickets/${selected.ticket_id}/messages`);
      setMessages(result.messages);
      setNotice("Your message was sent to the support team.");
    } catch (cause) { setError(friendlyError(cause)); }
    finally { setBusy(false); }
  }

  async function uploadAttachment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!selected || !file) return;
    const body = new FormData(); body.append("file", file);
    setBusy(true); setError("");
    try {
      await request(`/api/tickets/${selected.ticket_id}/attachments`, { method: "POST", body });
      setFile(null); setNotice("Attachment uploaded securely."); await openTicket(selected.ticket_id);
    } catch (cause) { setError(friendlyError(cause)); }
    finally { setBusy(false); }
  }

  async function downloadAttachment(attachmentId: number) {
    if (!selected) return;
    setBusy(true); setError("");
    try {
      const result = await request<{ download_url: string }>(`/api/tickets/${selected.ticket_id}/attachments/${attachmentId}/download`);
      window.open(result.download_url, "_blank", "noopener,noreferrer");
    } catch (cause) { setError(friendlyError(cause)); }
    finally { setBusy(false); }
  }

  async function submitFeedback(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!selected) return;
    setBusy(true); setError("");
    try {
      await request(`/api/tickets/${selected.ticket_id}/feedback`, { method: "POST", body: JSON.stringify({ rating, feedback_text: feedbackText.trim() || null }) });
      setFeedback({ submitted: true, feedback: { rating, feedback_text: feedbackText.trim() || null } });
      setNotice("Thank you. Your feedback has been recorded.");
    } catch (cause) { setError(friendlyError(cause)); }
    finally { setBusy(false); }
  }

  function startNew() {
    setConcern(""); setClarification(""); setAnalysis(null); setConfirmed(false); setStep(1); setSelected(null); setError(""); setNotice(""); submissionKey.current = null; setView("new");
  }

  return (
    <main className="min-h-screen bg-white dark:bg-slate-950 text-[#24202D] dark:text-slate-100 transition-colors duration-300">
      <header className="border-b border-gray-100 dark:border-slate-700 px-6 md:px-10 py-5 flex justify-between items-center gap-4">
        <div><p className="text-sm text-gray-600 dark:text-gray-300">Support / {view === "new" ? "New request" : "My requests"}</p><p className="text-xs text-gray-500 dark:text-gray-400 mt-1">{user?.full_name}</p></div>
        <div className="flex items-center gap-4"><span className="bg-[#F1F6D9] dark:bg-lime-950 text-[#414B20] dark:text-lime-200 rounded-xl px-4 py-3 text-xs font-bold">STUDENT PORTAL</span><ThemeToggle /></div>
      </header>
      <div className="max-w-6xl mx-auto px-6 py-10">
        <div className="flex gap-3 mb-8 flex-wrap"><button onClick={startNew} className={view === "new" ? button : subtle}>New request</button><button onClick={() => { setView("requests"); setSelected(null); setError(""); void loadTickets(); }} className={view === "requests" ? button : subtle}>My requests ({ticketTotal})</button></div>
        {error && <p role="alert" className="mb-5 rounded-xl bg-red-50 dark:bg-red-950 border border-red-200 dark:border-red-900 text-red-700 dark:text-red-200 p-4">{error}</p>}
        {notice && <p role="status" className="mb-5 rounded-xl bg-green-50 dark:bg-green-950 border border-green-200 dark:border-green-900 text-green-800 dark:text-green-200 p-4">{notice}</p>}

        {view === "new" && <>
          <p className="text-xs font-bold tracking-wide text-[#655078] dark:text-purple-300 mb-3">NEW SUPPORT REQUEST</p>
          <h1 className="text-4xl md:text-5xl font-bold tracking-tight">{step === 1 ? "Where can we help?" : step === 2 ? "A quick follow-up" : "Review your request"}</h1>
          <p className="text-gray-500 dark:text-gray-400 mt-3 mb-8">Describe what is happening. UniGuide will recommend a support team, and nothing is sent until you confirm.</p>
          <div className="grid grid-cols-1 md:grid-cols-[2fr_0.8fr] gap-5">
            <section className={panel}>
              {step === 1 && <>
                <h2 className="text-2xl font-bold mb-4">Describe your concern</h2>
                <label htmlFor="concern" className="text-sm text-gray-600 dark:text-gray-300">What happened, and what kind of help would you like?</label>
                <textarea id="concern" maxLength={5000} value={concern} onChange={(event) => setConcern(event.target.value)} placeholder="Describe your concern here…" className="w-full h-36 mt-4 p-4 rounded-xl border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 resize-y" />
                <p className="text-xs text-gray-500 dark:text-gray-400 mt-2">{concern.length}/5000. Share only information needed to explain your concern.</p>
                <div className="flex justify-end mt-7"><button disabled={concern.trim().length < 3 || busy} onClick={() => void analyze()} className={button}>{busy ? "Analyzing…" : "Analyze concern →"}</button></div>
              </>}
              {step === 2 && <>
                <h2 className="text-2xl font-bold mb-3">Could you clarify one detail?</h2>
                <p className="text-sm text-gray-600 dark:text-gray-300 mb-5">{analysis?.clarification_question || analysis?.message || "More information is needed before we can recommend a route."}</p>
                <label htmlFor="clarification" className="text-sm font-semibold">Your response</label>
                <textarea id="clarification" maxLength={2000} value={clarification} onChange={(event) => setClarification(event.target.value)} className="w-full h-28 mt-2 p-4 rounded-xl border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800" />
                <p className="text-xs text-gray-500 mt-2">Original concern: {concern}</p>
                <div className="flex justify-between mt-7"><button className={subtle} onClick={() => { setAnalysis(null); setStep(1); }}>Edit concern</button><button disabled={clarification.trim().length < 2 || busy} onClick={() => void analyze(clarification)} className={button}>{busy ? "Reviewing…" : "Review recommendation →"}</button></div>
              </>}
              {step === 3 && analysis && <>
                {analysis.status === "SINGLE_CONCERN" || analysis.status === "MULTI_CONCERN" ? <>
                  <div className="flex justify-between items-start gap-4 flex-wrap"><div><p className="text-xs font-bold text-[#53612D] dark:text-lime-300">AI RECOMMENDATION · HUMAN CONFIRMATION REQUIRED</p><h2 className="text-2xl font-bold mt-2">{analysis.concerns.length > 1 ? "Multiple support teams" : analysis.concerns[0]?.department}</h2></div><span className="rounded-lg bg-[#F1F6D9] dark:bg-lime-950 px-3 py-2 text-xs font-bold">{analysis.status.replaceAll("_", " ")}</span></div>
                  <p className="text-sm text-gray-600 dark:text-gray-300 mt-3">{analysis.message}</p>
                  <div className="space-y-4 mt-6">{analysis.concerns.map((item) => <article key={item.category} className="rounded-xl border border-gray-200 dark:border-slate-700 p-4"><div className="flex justify-between gap-3 flex-wrap"><h3 className="font-bold">{item.category_label || item.category}</h3><span className="text-sm text-gray-600 dark:text-gray-300">{item.department}</span></div><p className="text-sm text-gray-600 dark:text-gray-300 mt-2">{item.explanation}</p><p className="text-xs text-gray-500 mt-2">Model confidence: {Math.round(item.confidence * 100)}%</p></article>)}</div>
                  {(analysis.human_review_required || analysis.concerns.some((item) => item.human_review_required)) && <p className="mt-5 rounded-xl bg-amber-50 dark:bg-amber-950 text-amber-900 dark:text-amber-200 p-4 text-sm">This request is flagged for human review. The AI does not diagnose or replace university support staff.</p>}
                  <div className="border-t border-gray-200 dark:border-slate-700 mt-6 pt-5"><p className="text-xs font-bold text-gray-500 mb-2">ORIGINAL CONCERN</p><p className="text-sm">{concern}</p>{clarification && <><p className="text-xs font-bold text-gray-500 mt-4 mb-2">CLARIFICATION</p><p className="text-sm">{clarification}</p></>}</div>
                  <label className="flex items-start gap-3 mt-6 p-4 rounded-xl border border-[#DDD5E5] dark:border-slate-700"><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} className="mt-1 accent-[#50346D]"/><span className="text-sm">I reviewed these recommendations and want to submit {analysis.concerns.length > 1 ? "linked requests" : "this request"} to the displayed support team.</span></label>
                  <div className="flex justify-between gap-3 mt-6"><button className={subtle} onClick={() => setStep(1)}>Start over</button><button disabled={!confirmed || busy} onClick={() => void createTicket()} className={button}>{busy ? "Submitting…" : "Confirm and submit →"}</button></div>
                </> : <>
                  <h2 className="text-2xl font-bold">We need a different route</h2><p className="mt-3 text-sm text-gray-600 dark:text-gray-300">{analysis.message}</p><p className="mt-2 text-sm">Result: {analysis.status.replaceAll("_", " ")}</p><button onClick={() => { setAnalysis(null); setStep(1); }} className={`${button} mt-6`}>Edit concern</button>
                </>}
              </>}
            </section>
            <aside className="bg-[#F8F3FC] dark:bg-slate-900 border border-[#EEE4F5] dark:border-slate-700 rounded-2xl p-6 h-fit"><p className="text-xs font-bold text-[#655078] dark:text-purple-300">YOUR SUPPORT PATH</p><h2 className="text-6xl font-bold text-[#50346D] dark:text-purple-300 mt-3">0{step}</h2><h3 className="font-bold mt-2">Describe · Clarify · Confirm</h3><hr className="my-5 border-[#E5DCEB] dark:border-slate-700"/><p className="text-sm text-gray-600 dark:text-gray-300">AI analysis only recommends a route. Ticket creation needs your explicit confirmation.</p></aside>
          </div>
        </>}

        {view === "requests" && <>
          <p className="text-xs font-bold text-[#655078] dark:text-purple-300 mb-3">MY REQUESTS</p><h1 className="text-4xl font-bold mb-3">Track your requests</h1><p className="text-gray-500 dark:text-gray-400 mb-8">Updates and replies from your support team appear here.</p>
          {selected ? <div className="space-y-5">
            <button onClick={() => setSelected(null)} className="text-sm font-semibold text-[#50346D] dark:text-purple-300">← Back to requests</button>
            <section className={panel}><div className="flex justify-between items-start gap-4 flex-wrap"><div><p className="text-xs text-gray-500">{selected.ticket_number}</p><h2 className="text-2xl font-bold mt-1">{selected.category_label}</h2><p className="text-sm text-gray-600 dark:text-gray-300 mt-1">{selected.department || "Support team pending"} · {selected.status.replaceAll("_", " ")} · {selected.priority}</p></div><span className="text-xs text-gray-500">Submitted {dateLabel(selected.created_at)}</span></div><p className="mt-5 whitespace-pre-wrap">{selected.original_concern}</p>{selected.clarification_answer && <p className="text-sm text-gray-600 dark:text-gray-300 mt-3">Clarification: {selected.clarification_answer}</p>}
              {selected.linked_tickets.length > 1 && <div className="mt-5 rounded-xl bg-[#F8F3FC] dark:bg-slate-800 p-4"><p className="font-semibold text-sm">Linked concerns</p><div className="mt-2 space-y-1">{selected.linked_tickets.map((linked) => <p key={linked.ticket_id} className="text-sm">{linked.ticket_number} · {linked.status.replaceAll("_", " ")}</p>)}</div></div>}
              <h3 className="font-bold mt-7 mb-3">Request history</h3>{selected.history.length ? <ol className="space-y-3">{selected.history.map((entry, index) => <li key={`${entry.created_at}-${index}`} className="border-l-2 border-[#DDF477] pl-4 py-1"><p className="font-semibold text-sm">{entry.new_state?.replaceAll("_", " ") || "Update"}</p>{entry.note && <p className="text-sm text-gray-600 dark:text-gray-300 mt-1">{entry.note}</p>}<p className="text-xs text-gray-500 mt-1">{dateLabel(entry.created_at)}</p></li>)}</ol> : <p className="text-sm text-gray-500">No history updates yet.</p>}
              {selected.attachments?.length ? <><h3 className="font-bold mt-7 mb-3">Attachments</h3><div className="space-y-2">{selected.attachments.map((attachment) => <div key={attachment.attachment_id} className="flex justify-between items-center gap-3 text-sm"><span>{attachment.file_name} · {(attachment.file_size / 1024).toFixed(0)} KB</span><button onClick={() => void downloadAttachment(attachment.attachment_id)} className="text-[#50346D] dark:text-purple-300 font-semibold">Secure download</button></div>)}</div></> : null}
              <form onSubmit={uploadAttachment} className="mt-6 border-t border-gray-200 dark:border-slate-700 pt-5"><label className="block text-sm font-semibold">Attach a file (PDF, PNG, JPG or DOCX; max 5 MB)</label><div className="flex gap-3 mt-2 flex-wrap"><input type="file" accept=".pdf,.png,.jpg,.jpeg,.docx" onChange={(event) => setFile(event.target.files?.[0] || null)} className="text-sm"/><button disabled={!file || busy} className={subtle}>Upload privately</button></div></form>
            </section>
            <section className={panel}><h3 className="text-xl font-bold mb-4">Messages with the support team</h3><div className="space-y-3 mb-5">{messages.length ? messages.map((item) => <article key={item.message_id} className="rounded-xl bg-[#F8F3FC] dark:bg-slate-800 p-4"><div className="flex justify-between gap-3 text-xs text-gray-500"><span>{item.sender_name} · {item.sender_role}</span><time>{dateLabel(item.created_at)}</time></div><p className="mt-2 whitespace-pre-wrap text-sm">{item.message}</p></article>) : <p className="text-sm text-gray-500">No public messages yet.</p>}</div><form onSubmit={sendMessage} className="flex flex-col sm:flex-row gap-3"><textarea value={messageText} onChange={(event) => setMessageText(event.target.value)} maxLength={5000} placeholder="Write a message to the support team" className="flex-1 rounded-xl border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 p-3"/><button disabled={busy || !messageText.trim()} className={button}>Send</button></form></section>
            {selected.status === "RESOLVED" && <section className={panel}><h3 className="text-xl font-bold">How was the support?</h3>{feedback?.submitted ? <p className="mt-3 text-sm">Feedback received · {feedback.feedback?.rating}/5</p> : <form onSubmit={submitFeedback} className="mt-4 space-y-4"><label className="block text-sm font-semibold">Rating <select value={rating} onChange={(event) => setRating(Number(event.target.value))} className="ml-3 border rounded-lg p-2 dark:bg-slate-800">{[5,4,3,2,1].map((value) => <option key={value} value={value}>{value} / 5</option>)}</select></label><textarea maxLength={5000} value={feedbackText} onChange={(event) => setFeedbackText(event.target.value)} placeholder="Optional feedback" className="w-full rounded-xl border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 p-3"/><button disabled={busy} className={button}>Send feedback</button></form>}</section>}
          </div> : <section className={panel}>{tickets.length ? <div className="overflow-x-auto"><table className="w-full min-w-[650px] text-left"><thead><tr className="text-xs text-gray-500"><th className="p-3">REFERENCE</th><th className="p-3">SUPPORT TEAM</th><th className="p-3">STATUS</th><th className="p-3">CREATED</th><th className="p-3"></th></tr></thead><tbody>{tickets.map((ticket) => <tr key={ticket.ticket_id} className="border-t border-gray-200 dark:border-slate-700 text-sm"><td className="p-3"><span className="font-semibold">{ticket.ticket_number}</span><span className="block text-xs text-gray-500 mt-1">{ticket.category_label}</span></td><td className="p-3">{ticket.department || "Pending"}</td><td className="p-3">{ticket.status.replaceAll("_", " ")}</td><td className="p-3">{dateLabel(ticket.created_at)}</td><td className="p-3"><button onClick={() => void openTicket(ticket.ticket_id)} className="font-semibold text-[#50346D] dark:text-purple-300">View</button></td></tr>)}</tbody></table><div className="flex justify-between items-center gap-3 p-3 text-sm"><button disabled={ticketOffset===0||busy} onClick={()=>void loadTickets(Math.max(0,ticketOffset-50))} className="text-[#50346D] dark:text-purple-300 font-semibold disabled:opacity-40">← Previous</button><span className="text-gray-500">Page {Math.floor(ticketOffset/50)+1} of {Math.max(1,Math.ceil(ticketTotal/50))}</span><button disabled={ticketOffset+50>=ticketTotal||busy} onClick={()=>void loadTickets(ticketOffset+50)} className="text-[#50346D] dark:text-purple-300 font-semibold disabled:opacity-40">Next →</button></div></div> : <div><h2 className="text-xl font-bold">No requests yet</h2><p className="text-sm text-gray-500 mt-2">Your confirmed support requests will appear here.</p><button onClick={startNew} className={`${button} mt-5`}>Create a request →</button></div>}</section>}
        </>}
      </div>
    </main>
  );
}
