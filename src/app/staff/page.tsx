"use client";

import { useState } from "react";
import ThemeToggle from "../ThemeToggle";

export default function StaffDashboard() {
  const [selected, setSelected] = useState(0);
  const [assignee, setAssignee] = useState("Jordan Lee");
  const [status, setStatus] = useState("In progress");
  const [message, setMessage] = useState("");
  const [updates, setUpdates] = useState<string[]>([]);

  const requests = [
    {
      id: "UG-1042",
      title: "Academic support request",
      status: "In progress",
      concern:
        "I'm behind in two classes and need to talk to someone about my options before the withdrawal deadline.",
      clarification: "Discuss course options or withdrawal",
    },
    {
      id: "UG-1038",
      title: "Course planning question",
      status: "New",
      concern:
        "I need help selecting the right courses for my next semester.",
      clarification: "Course planning guidance",
    },
    {
      id: "UG-1031",
      title: "Registration guidance",
      status: "Waiting on student",
      concern: "I am facing an issue with my course registration.",
      clarification: "General registration support",
    },
  ];

  const current = requests[selected];

  function postUpdate() {
    if (!message.trim()) return;

    setUpdates([...updates, message.trim()]);
    setMessage("");
    alert("Update posted successfully!");
  }

  return (
    <main className="min-h-screen bg-white dark:bg-slate-950 text-[#24202D] dark:text-white transition-colors duration-300">
      <header className="border-b border-gray-100 dark:border-slate-800 px-6 md:px-10 py-5 flex justify-between items-center">
        <div className="text-sm text-gray-600 dark:text-gray-300">
          Staff / Team queue
        </div>

        <div className="flex flex-col items-end gap-3">
          <span className="bg-[#F1F6D9] text-[#414B20] rounded-xl px-4 py-2 text-xs font-bold">
            STAFF PORTAL
          </span>

          <ThemeToggle />
        </div>
      </header>

      <div className="max-w-6xl mx-auto px-6 py-10">
        <p className="text-xs font-bold tracking-wide text-[#655078] dark:text-purple-300 mb-3">
          ACADEMIC ADVISING
        </p>

        <h1 className="text-4xl md:text-5xl font-bold tracking-tight">
          Team queue
        </h1>

        <p className="text-gray-500 dark:text-gray-400 mt-3 mb-8">
          Review assigned requests, manage ownership, and keep students informed.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-[0.8fr_1.5fr] gap-5">
          <section className="border border-gray-200 dark:border-slate-700 rounded-2xl p-5 shadow-sm h-fit bg-white dark:bg-slate-900">
            <div className="flex justify-between items-center mb-5">
              <h2 className="text-lg font-bold">
                Assigned requests
              </h2>

              <span className="bg-[#F0EAF6] text-[#50346D] px-3 py-1 rounded-lg text-sm font-bold">
                {requests.length}
              </span>
            </div>

            {requests.map((item, index) => (
              <button
                key={item.id}
                onClick={() => {
                  setSelected(index);
                  setStatus(item.status);
                  setAssignee("Jordan Lee");
                  setUpdates([]);
                }}
                className={`w-full text-left p-4 rounded-xl border mb-3 transition ${
                  selected === index
                    ? "border-[#DCCCEB] bg-[#F7F2FB] dark:bg-slate-800 dark:border-purple-500"
                    : "border-gray-200 bg-white hover:bg-gray-50 dark:border-slate-700 dark:bg-slate-900 dark:hover:bg-slate-800"
                }`}
              >
                <p className="text-xs font-bold text-gray-500 dark:text-gray-400">
                  {item.id}
                </p>

                <h3 className="font-bold mt-1">
                  {item.title}
                </h3>

                <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
                  {item.status}
                </p>
              </button>
            ))}
          </section>

          <section className="border border-gray-200 dark:border-slate-700 rounded-2xl p-6 shadow-sm bg-white dark:bg-slate-900">
            <div className="flex justify-between items-center gap-3 flex-wrap">
              <p className="text-xs font-bold text-gray-500 dark:text-gray-400">
                {current.id}
              </p>

              <span
                className={`px-4 py-2 rounded-lg text-xs font-bold ${
                  status === "In progress"
                    ? "bg-[#EAF5B9] text-[#465522]"
                    : "bg-[#F0EAF6] text-[#50346D]"
                }`}
              >
                ● {status}
              </span>
            </div>

            <h2 className="text-2xl font-bold mt-5 mb-5">
              {current.title}
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-5">
              <select
                value={assignee}
                onChange={(e) => setAssignee(e.target.value)}
                className="border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 text-gray-800 dark:text-white rounded-xl px-4 py-3 text-sm outline-none focus:border-[#8060A3]"
              >
                <option>Jordan Lee</option>
                <option>Alex Morgan</option>
                <option>Sarah Wilson</option>
              </select>

              <select
                value={status}
                onChange={(e) => setStatus(e.target.value)}
                className="border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 text-gray-800 dark:text-white rounded-xl px-4 py-3 text-sm outline-none focus:border-[#8060A3]"
              >
                <option>New</option>
                <option>In progress</option>
                <option>Waiting on student</option>
                <option>Resolved</option>
              </select>
            </div>

            <hr className="border-gray-200 dark:border-slate-700 mb-5" />

            <p className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-3">
              STUDENT CONCERN
            </p>

            <p className="text-sm leading-6 text-gray-700 dark:text-gray-300">
              {current.concern}
            </p>

            <p className="text-sm text-gray-500 dark:text-gray-400 mt-3">
              Clarification: {current.clarification}
            </p>

            <hr className="border-gray-200 dark:border-slate-700 my-5" />

            <h3 className="text-lg font-bold mb-4">
              Update the student
            </h3>

            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Write a message for the student..."
              className="w-full h-28 p-4 rounded-xl border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 text-gray-800 dark:text-white placeholder:text-gray-400 outline-none focus:border-[#8060A3] resize-none text-sm"
            />

            <div className="flex justify-between items-center gap-3 mt-4 flex-wrap">
              <p className="text-xs text-gray-500 dark:text-gray-400">
                Visible to the student
              </p>

              <button
                onClick={postUpdate}
                disabled={!message.trim()}
                className="bg-[#35204D] dark:bg-purple-700 text-white px-6 py-3 rounded-xl font-semibold text-sm disabled:opacity-40"
              >
                Post update →
              </button>
            </div>

            {updates.length > 0 && (
              <div className="mt-6 border-t border-gray-200 dark:border-slate-700 pt-5">
                <h3 className="font-bold mb-3">
                  Posted updates
                </h3>

                {updates.map((item, index) => (
                  <div
                    key={index}
                    className="bg-[#F7F2FB] dark:bg-slate-800 rounded-xl p-4 mb-3 text-sm text-gray-800 dark:text-gray-200"
                  >
                    {item}
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}
