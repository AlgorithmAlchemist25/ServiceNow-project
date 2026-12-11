"use client";

import { useState } from "react";
import ThemeToggle from "../../ThemeToggle";

type Rule = {
  priority: number;
  name: string;
  condition: string;
  team: string;
  status: string;
};

export default function RoutingRules() {
  const [rules, setRules] = useState<Rule[]>([
    {
      priority: 1,
      name: "Course options",
      condition: "Course changes or withdrawal",
      team: "Academic Advising",
      status: "Active",
    },
    {
      priority: 2,
      name: "Study support",
      condition: "Tutoring or study skills",
      team: "Learning Support",
      status: "Active",
    },
    {
      priority: 3,
      name: "Fees and funding",
      condition: "Tuition, bursaries, or aid",
      team: "Financial Aid",
      status: "Active",
    },
    {
      priority: 4,
      name: "General support",
      condition: "No earlier rule matches",
      team: "Student Services",
      status: "Active",
    },
  ]);

  const [showForm, setShowForm] = useState(false);
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [condition, setCondition] = useState("");
  const [team, setTeam] = useState("Academic Advising");

  function openNewRule() {
    setEditingIndex(null);
    setName("");
    setCondition("");
    setTeam("Academic Advising");
    setShowForm(true);
  }

  function editRule(index: number) {
    const rule = rules[index];

    setEditingIndex(index);
    setName(rule.name);
    setCondition(rule.condition);
    setTeam(rule.team);
    setShowForm(true);
  }

  function saveRule() {
    if (!name.trim() || !condition.trim()) return;

    if (editingIndex !== null) {
      setRules(
        rules.map((rule, index) =>
          index === editingIndex
            ? { ...rule, name: name.trim(), condition: condition.trim(), team }
            : rule
        )
      );
    } else {
      setRules([
        ...rules,
        {
          priority: rules.length + 1,
          name: name.trim(),
          condition: condition.trim(),
          team,
          status: "Active",
        },
      ]);
    }

    setShowForm(false);
  }

  function toggleStatus(index: number) {
    setRules(
      rules.map((rule, i) =>
        i === index
          ? {
              ...rule,
              status: rule.status === "Active" ? "Inactive" : "Active",
            }
          : rule
      )
    );
  }

  return (
    <main className="min-h-screen bg-white dark:bg-slate-950 text-[#24202D] dark:text-white transition-colors">
      <header className="border-b border-gray-100 dark:border-slate-700 bg-white dark:bg-slate-900 px-6 md:px-10 py-5 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div className="text-sm text-gray-600 dark:text-gray-300">
          Admin / Routing rules
        </div>

        <div className="flex items-center gap-4 flex-wrap">
          <ThemeToggle />
          <span className="bg-[#F1F6D9] dark:bg-lime-950 text-[#414B20] dark:text-lime-300 rounded-xl px-4 py-2 text-xs font-bold">
            ADMIN CONSOLE
          </span>
        </div>
      </header>

      <div className="max-w-6xl mx-auto px-6 py-10">
        <p className="text-xs font-bold tracking-wide text-[#655078] dark:text-purple-300 mb-3">
          SERVICE CONFIGURATION
        </p>

        <h1 className="text-4xl md:text-5xl font-bold tracking-tight">
          Routing rules
        </h1>

        <p className="text-gray-500 dark:text-gray-400 mt-3 mb-8">
          Manage how a student's concern is matched to a university support team.
        </p>

        <div className="bg-[#F8F3FC] dark:bg-slate-900 border border-[#EEE4F5] dark:border-slate-700 rounded-2xl p-5 flex flex-wrap items-center gap-4 mb-6">
          <span className="bg-[#DDF477] dark:bg-lime-900 text-[#303A15] dark:text-lime-200 px-4 py-2 rounded-lg text-xs font-bold">
            POLICY
          </span>

          <p className="text-sm font-semibold">
            Rules recommend a team. Only student confirmation creates a ticket.
          </p>
        </div>

        <section className="border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-900 rounded-2xl p-5 md:p-6 shadow-sm">
          <div className="flex justify-between items-center gap-3 mb-5 flex-wrap">
            <div>
              <h2 className="text-xl font-bold">Recommendation rules</h2>
              <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
                Rules are evaluated in priority order.
              </p>
            </div>

            <button
              onClick={openNewRule}
              className="bg-[#35204D] dark:bg-purple-700 text-white px-5 py-3 rounded-xl text-sm font-semibold hover:bg-[#50346D] dark:hover:bg-purple-600 transition"
            >
              + New rule
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full min-w-[700px] text-left">
              <thead>
                <tr className="bg-gray-50 dark:bg-slate-800 text-xs text-gray-500 dark:text-gray-300">
                  <th className="p-3">PRIORITY</th>
                  <th className="p-3">RULE</th>
                  <th className="p-3">MATCH CONDITION</th>
                  <th className="p-3">TEAM</th>
                  <th className="p-3">STATUS</th>
                  <th className="p-3">ACTION</th>
                </tr>
              </thead>

              <tbody>
                {rules.map((rule, index) => (
                  <tr
                    key={index}
                    className="border-t border-gray-200 dark:border-slate-700 text-sm"
                  >
                    <td className="p-4 font-medium">
                      {String(index + 1).padStart(2, "0")}
                    </td>

                    <td className="p-4 font-bold">{rule.name}</td>

                    <td className="p-4 text-gray-600 dark:text-gray-300">
                      {rule.condition}
                    </td>

                    <td className="p-4">{rule.team}</td>

                    <td className="p-4">
                      <button
                        onClick={() => toggleStatus(index)}
                        className={`px-3 py-2 rounded-lg text-xs font-bold ${
                          rule.status === "Active"
                            ? "bg-[#EAF5B9] dark:bg-lime-950 text-[#465522] dark:text-lime-300"
                            : "bg-gray-100 dark:bg-slate-700 text-gray-500 dark:text-gray-300"
                        }`}
                      >
                        {rule.status}
                      </button>
                    </td>

                    <td className="p-4">
                      <button
                        onClick={() => editRule(index)}
                        className="font-semibold text-[#50346D] dark:text-purple-300 hover:underline"
                      >
                        Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <p className="text-xs text-gray-500 dark:text-gray-400 mt-6">
          Example configuration. Teams and priority order are managed by the university.
        </p>

        {showForm && (
          <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-5 z-50">
            <div className="bg-white dark:bg-slate-900 text-[#24202D] dark:text-white rounded-2xl p-6 w-full max-w-lg shadow-xl">
              <h2 className="text-2xl font-bold mb-6">
                {editingIndex !== null ? "Edit rule" : "Create new rule"}
              </h2>

              <label className="text-sm font-semibold">Rule name</label>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Enter rule name"
                className="w-full border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 rounded-xl p-3 mt-2 mb-5 outline-none focus:border-[#8060A3]"
              />

              <label className="text-sm font-semibold">Match condition</label>
              <input
                value={condition}
                onChange={(e) => setCondition(e.target.value)}
                placeholder="Enter match condition"
                className="w-full border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 rounded-xl p-3 mt-2 mb-5 outline-none focus:border-[#8060A3]"
              />

              <label className="text-sm font-semibold">Support team</label>
              <select
                value={team}
                onChange={(e) => setTeam(e.target.value)}
                className="w-full border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 rounded-xl p-3 mt-2 mb-7 outline-none"
              >
                <option>Academic Advising</option>
                <option>Learning Support</option>
                <option>Financial Aid</option>
                <option>Student Services</option>
              </select>

              <div className="flex justify-end gap-3">
                <button
                  onClick={() => setShowForm(false)}
                  className="px-5 py-3 rounded-xl border border-gray-200 dark:border-slate-600 text-sm font-semibold"
                >
                  Cancel
                </button>

                <button
                  onClick={saveRule}
                  disabled={!name.trim() || !condition.trim()}
                  className="px-5 py-3 rounded-xl bg-[#35204D] dark:bg-purple-700 text-white text-sm font-semibold disabled:opacity-40"
                >
                  Save rule
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </main>
  );
}
