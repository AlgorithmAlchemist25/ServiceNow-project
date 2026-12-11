"use client";

import { useState } from "react";
import ThemeToggle from "../ThemeToggle";

export default function StudentPortal() {
  const [step, setStep] = useState(1);
  const [view, setView] = useState("new");
  const [concern, setConcern] = useState("");
  const [clarification, setClarification] = useState(
    "Discuss course options or withdrawal"
  );
  const [ticketCreated, setTicketCreated] = useState(false);

  const team =
    clarification === "Discuss course options or withdrawal"
      ? "Academic Advising"
      : clarification === "Find tutoring or study support"
      ? "Learning Support"
      : "Student Services";

  const ticketId = "UG-1042";

  function createTicket() {
    setTicketCreated(true);
    setView("requests");
  }

  const buttonStyle =
    "bg-[#35204D] text-white px-6 py-3 rounded-xl font-semibold hover:bg-[#50346D] transition";

  const inactiveStyle =
    "bg-gray-100 dark:bg-slate-800 text-gray-600 dark:text-gray-300";

  return (
    <main className="min-h-screen bg-white dark:bg-slate-950 text-[#24202D] dark:text-slate-100 transition-colors duration-300">
      <header className="border-b border-gray-100 dark:border-slate-700 px-6 md:px-10 py-5 flex justify-between items-center">
        <div className="text-sm text-gray-600 dark:text-gray-300">
          Support / {view === "new" ? "New request" : "My requests"}
        </div>

        <div className="flex flex-col items-end gap-3">
          <span className="bg-[#F1F6D9] dark:bg-lime-950 text-[#414B20] dark:text-lime-200 rounded-xl px-4 py-3 text-xs font-bold">
            STUDENT PORTAL
          </span>

          <ThemeToggle />
        </div>
      </header>

      <div className="max-w-6xl mx-auto px-6 py-10">
        <div className="flex gap-3 mb-8 flex-wrap">
          <button
            onClick={() => {
              setView("new");
              setStep(1);
            }}
            className={`px-4 py-2 rounded-lg text-sm font-semibold transition ${
              view === "new"
                ? "bg-[#35204D] text-white"
                : inactiveStyle
            }`}
          >
            New Request
          </button>

          <button
            onClick={() => setView("requests")}
            className={`px-4 py-2 rounded-lg text-sm font-semibold transition ${
              view === "requests"
                ? "bg-[#35204D] text-white"
                : inactiveStyle
            }`}
          >
            My Requests
          </button>
        </div>

        {view === "new" && (
          <>
            <p className="text-xs font-bold tracking-wide text-[#655078] dark:text-purple-300 mb-3">
              NEW SUPPORT REQUEST
            </p>

            <h1 className="text-4xl md:text-5xl font-bold tracking-tight">
              {step === 1
                ? "Where can we help?"
                : step === 2
                ? "A quick follow-up"
                : "Review your request"}
            </h1>

            <p className="text-gray-500 dark:text-gray-400 mt-3 mb-8">
              {step === 1
                ? "Tell us what's going on in your own words. You don't need to know which office to contact."
                : step === 2
                ? "One detail will help us recommend the right university support team."
                : "Check your details and the recommended team before anything is sent."}
            </p>

            <div className="grid grid-cols-1 md:grid-cols-[2fr_0.8fr] gap-5">
              <section className="border border-gray-200 dark:border-slate-700 rounded-2xl p-6 md:p-7 shadow-sm bg-white dark:bg-slate-900">
                {step === 1 && (
                  <>
                    <h2 className="text-2xl font-bold mb-4">
                      Describe your concern
                    </h2>

                    <label className="text-sm text-gray-600 dark:text-gray-300">
                      What happened, and what kind of help would you like?
                    </label>

                    <textarea
                      value={concern}
                      onChange={(e) => setConcern(e.target.value)}
                      placeholder="Describe your concern here..."
                      className="w-full h-36 mt-4 p-4 rounded-xl border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 text-gray-900 dark:text-white placeholder:text-gray-400 outline-none focus:border-[#8060A3] resize-none"
                    />

                    <p className="text-xs text-gray-500 dark:text-gray-400 mt-3">
                      Share only the information needed to explain your concern.
                    </p>

                    <div className="flex justify-end mt-8">
                      <button
                        disabled={!concern.trim()}
                        onClick={() => setStep(2)}
                        className={`${buttonStyle} disabled:opacity-40`}
                      >
                        Continue →
                      </button>
                    </div>
                  </>
                )}

                {step === 2 && (
                  <>
                    <h2 className="text-2xl font-bold mb-3">
                      What would help most right now?
                    </h2>

                    <p className="text-sm text-gray-500 dark:text-gray-400 mb-6">
                      Choose the option closest to what you need.
                    </p>

                    {[
                      "Discuss course options or withdrawal",
                      "Find tutoring or study support",
                      "I'm not sure yet",
                    ].map((option) => (
                      <label
                        key={option}
                        className={`flex items-center gap-3 p-4 border rounded-xl mb-3 cursor-pointer transition ${
                          clarification === option
                            ? "border-[#8060A3] bg-[#F7F2FB] dark:bg-purple-950 dark:border-purple-500"
                            : "border-gray-200 dark:border-slate-700 hover:bg-gray-50 dark:hover:bg-slate-800"
                        }`}
                      >
                        <input
                          type="radio"
                          name="clarification"
                          value={option}
                          checked={clarification === option}
                          onChange={() => setClarification(option)}
                          className="accent-[#50346D]"
                        />

                        <span className="text-sm font-medium">
                          {option}
                        </span>
                      </label>
                    ))}

                    <div className="border-t border-gray-200 dark:border-slate-700 mt-7 pt-5">
                      <p className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-3">
                        YOUR ORIGINAL CONCERN
                      </p>

                      <p className="text-sm text-gray-600 dark:text-gray-300">
                        {concern}
                      </p>
                    </div>

                    <div className="flex justify-between mt-8">
                      <button
                        onClick={() => setStep(1)}
                        className="text-gray-600 dark:text-gray-300 font-semibold"
                      >
                        ← Back
                      </button>

                      <button
                        onClick={() => setStep(3)}
                        className={buttonStyle}
                      >
                        Review recommendation →
                      </button>
                    </div>
                  </>
                )}

                {step === 3 && (
                  <>
                    <div className="bg-[#F5F8E9] dark:bg-lime-950 border border-[#E6EDC6] dark:border-lime-900 p-5 rounded-xl mb-6">
                      <p className="text-xs font-bold text-[#53612D] dark:text-lime-300">
                        RECOMMENDED TEAM
                      </p>

                      <h2 className="text-2xl font-bold mt-2">
                        {team}
                      </h2>

                      <p className="text-sm text-gray-600 dark:text-gray-300 mt-2">
                        {team === "Academic Advising"
                          ? "This team can help you understand course options and withdrawal."
                          : team === "Learning Support"
                          ? "This team can help you with tutoring and study support."
                          : "This team can help you identify the right student support service."}
                      </p>
                    </div>

                    <p className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-3">
                      YOUR CONCERN
                    </p>

                    <p className="text-sm mb-6">
                      {concern}
                    </p>

                    <hr className="border-gray-200 dark:border-slate-700 mb-5" />

                    <p className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-3">
                      CLARIFICATION
                    </p>

                    <p className="text-sm">
                      {clarification}
                    </p>

                    <div className="flex justify-between mt-9">
                      <button
                        onClick={() => setStep(2)}
                        className="text-gray-600 dark:text-gray-300 font-semibold"
                      >
                        ← Back
                      </button>

                      <button
                        onClick={createTicket}
                        className={buttonStyle}
                      >
                        Confirm and create ticket →
                      </button>
                    </div>

                    <p className="text-xs text-gray-500 dark:text-gray-400 mt-5">
                      Confirming sends this request to {team}.
                    </p>
                  </>
                )}
              </section>

              <aside className="bg-[#F8F3FC] dark:bg-slate-900 border border-[#EEE4F5] dark:border-slate-700 rounded-2xl p-6 h-fit">
                <p className="text-xs font-bold text-[#655078] dark:text-purple-300">
                  YOUR SUPPORT PATH
                </p>

                <h2 className="text-6xl font-bold text-[#50346D] dark:text-purple-300 mt-3">
                  0{step}
                </h2>

                <h3 className="font-bold mt-2">
                  One request, three steps
                </h3>

                <hr className="my-5 border-[#E5DCEB] dark:border-slate-700" />

                {["Describe", "Clarify", "Review"].map((item, index) => (
                  <div
                    key={item}
                    className="flex items-center gap-3 mb-4"
                  >
                    <span
                      className={`w-8 h-8 rounded-lg flex items-center justify-center text-sm font-bold ${
                        step === index + 1
                          ? "bg-[#DDF477] text-[#303A15]"
                          : step > index + 1
                          ? "bg-[#E9E2F1] dark:bg-purple-950 text-[#50346D] dark:text-purple-200"
                          : "bg-white dark:bg-slate-800 text-gray-500 dark:text-gray-300"
                      }`}
                    >
                      {step > index + 1 ? "✓" : index + 1}
                    </span>

                    <span className="text-sm font-semibold">
                      {item}
                    </span>
                  </div>
                ))}

                <hr className="my-5 border-[#E5DCEB] dark:border-slate-700" />

                <p className="text-sm text-gray-600 dark:text-gray-300">
                  A ticket is created only after you confirm.
                </p>
              </aside>
            </div>
          </>
        )}

        {view === "requests" && (
          <>
            <p className="text-xs font-bold text-[#655078] dark:text-purple-300 mb-3">
              MY REQUESTS / {ticketCreated ? ticketId : "NO REQUESTS"}
            </p>

            <h1 className="text-4xl font-bold mb-3">
              {ticketCreated
                ? "Academic support request"
                : "My requests"}
            </h1>

            <p className="text-gray-500 dark:text-gray-400 mb-8">
              Follow your request and see the latest updates from your support team.
            </p>

            {!ticketCreated ? (
              <div className="border border-gray-200 dark:border-slate-700 rounded-2xl p-8 bg-white dark:bg-slate-900">
                <h2 className="text-xl font-bold">
                  No requests yet
                </h2>

                <p className="text-gray-500 dark:text-gray-400 text-sm mt-2">
                  Your submitted support requests will appear here.
                </p>

                <button
                  onClick={() => setView("new")}
                  className={`${buttonStyle} mt-5`}
                >
                  Create a request →
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-[2fr_0.8fr] gap-5">
                <section className="border border-gray-200 dark:border-slate-700 rounded-2xl p-6 bg-white dark:bg-slate-900">
                  <h2 className="text-2xl font-bold mb-6">
                    Request activity
                  </h2>

                  {[
                    {
                      title: "In progress",
                      desc: `${team} is reviewing your request.`,
                      time: "Just now",
                    },
                    {
                      title: `Assigned to ${team}`,
                      desc: "Your request was routed to the team you confirmed.",
                      time: "Just now",
                    },
                    {
                      title: "Request submitted",
                      desc: "Your request was created after you confirmed.",
                      time: "Just now",
                    },
                  ].map((item, index) => (
                    <div
                      key={item.title}
                      className="flex gap-4 py-5 border-b border-gray-200 dark:border-slate-700 last:border-0"
                    >
                      <span
                        className={`w-9 h-9 shrink-0 rounded-lg flex items-center justify-center ${
                          index === 0
                            ? "bg-[#DDF477] text-[#303A15]"
                            : "bg-[#F0EAF6] dark:bg-purple-950 text-[#50346D] dark:text-purple-200"
                        }`}
                      >
                        {index === 0 ? "●" : "✓"}
                      </span>

                      <div>
                        <h3 className="font-bold">
                          {item.title}
                        </h3>

                        <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
                          {item.desc}
                        </p>

                        <p className="text-xs text-gray-400 dark:text-gray-500 mt-2">
                          {item.time}
                        </p>
                      </div>
                    </div>
                  ))}
                </section>

                <aside className="border border-gray-200 dark:border-slate-700 rounded-2xl p-6 h-fit bg-white dark:bg-slate-900">
                  <p className="text-xs font-bold text-gray-500 dark:text-gray-400">
                    AT A GLANCE
                  </p>

                  <h2 className="text-3xl font-bold mt-3">
                    {ticketId}
                  </h2>

                  <span className="inline-block bg-[#EAF5B9] dark:bg-lime-950 text-[#465522] dark:text-lime-200 text-xs font-bold px-4 py-2 rounded-lg mt-4">
                    ● In progress
                  </span>

                  <hr className="my-5 border-gray-200 dark:border-slate-700" />

                  <p className="text-xs font-bold text-gray-500 dark:text-gray-400">
                    SUPPORT TEAM
                  </p>

                  <p className="font-bold mt-2">
                    {team}
                  </p>

                  <p className="text-xs font-bold text-gray-500 dark:text-gray-400 mt-5">
                    CREATED
                  </p>

                  <p className="text-sm mt-2">
                    Today
                  </p>
                </aside>
              </div>
            )}
          </>
        )}
      </div>
    </main>
  );
}
