"use client";

import ThemeToggle from "../../ThemeToggle";

const weeklyData = [
  { date: "16 Nov", requests: 48 },
  { date: "23 Nov", requests: 59 },
  { date: "30 Nov", requests: 65 },
  { date: "7 Dec", requests: 76 },
];

const teamData = [
  { name: "Academic Advising", requests: 98 },
  { name: "Learning Support", requests: 64 },
  { name: "Financial Aid", requests: 51 },
  { name: "Student Services", requests: 35 },
];

export default function AdminAnalytics() {
  return (
    <div className="min-h-screen bg-[#F8F6FA] dark:bg-slate-950 text-[#292333] dark:text-white transition-colors">
      <header className="bg-white dark:bg-slate-900 border-b border-[#EAE5EF] dark:border-slate-700 px-6 md:px-8 py-5 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <p className="text-sm text-[#806B91] dark:text-purple-300">UniGuide / Admin</p>
          <h1 className="text-2xl font-bold mt-1">Service Analytics</h1>
        </div>

        <div className="flex items-center gap-4 flex-wrap">
          <ThemeToggle />
          <span className="text-sm text-gray-500 dark:text-gray-300">Administrator</span>
          <div className="w-10 h-10 rounded-full bg-[#E9DDF4] dark:bg-purple-900 flex items-center justify-center font-bold text-[#50346D] dark:text-purple-200">
            A
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto p-6 md:p-8">
        <div className="flex flex-col sm:flex-row justify-between sm:items-center gap-4 mb-8">
          <div>
            <h2 className="text-xl font-semibold">Overview</h2>
            <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
              Monitor student support service performance.
            </p>
          </div>

          <select className="border border-[#DDD5E5] dark:border-slate-600 rounded-lg px-4 py-2 bg-white dark:bg-slate-800 text-sm outline-none">
            <option>Last 4 weeks</option>
            <option>Last 7 days</option>
            <option>Last 3 months</option>
          </select>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5 mb-8">
          <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-[#EAE5EF] dark:border-slate-700 shadow-sm">
            <p className="text-sm text-gray-500 dark:text-gray-400">Requests Submitted</p>
            <h3 className="text-4xl font-bold mt-3">248</h3>
            <p className="text-xs text-gray-400 mt-2">Total requests received</p>
          </div>

          <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-[#EAE5EF] dark:border-slate-700 shadow-sm">
            <p className="text-sm text-gray-500 dark:text-gray-400">Requests Resolved</p>
            <h3 className="text-4xl font-bold mt-3">193</h3>
            <p className="text-xs text-gray-400 mt-2">Successfully resolved</p>
          </div>

          <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-[#EAE5EF] dark:border-slate-700 shadow-sm">
            <p className="text-sm text-gray-500 dark:text-gray-400">Median First Response</p>
            <h3 className="text-4xl font-bold mt-3">
              1.2 <span className="text-xl">days</span>
            </h3>
            <p className="text-xs text-gray-400 mt-2">Average response performance</p>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-[#EAE5EF] dark:border-slate-700 p-6 mb-8 shadow-sm">
          <h3 className="text-lg font-semibold">Weekly Request Volume</h3>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1 mb-8">
            Number of requests submitted each week
          </p>

          <div className="flex items-end justify-around gap-4 h-64 border-b border-l border-[#EAE5EF] dark:border-slate-700 px-4">
            {weeklyData.map((item) => (
              <div key={item.date} className="flex flex-col items-center justify-end h-full gap-2">
                <span className="text-sm font-semibold">{item.requests}</span>

                <div
                  className="w-12 sm:w-20 bg-[#604477] dark:bg-purple-400 rounded-t-lg transition-all"
                  style={{ height: `${(item.requests / 80) * 170}px` }}
                />

                <span className="text-xs text-gray-500 dark:text-gray-400 mb-2">
                  {item.date}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-[#EAE5EF] dark:border-slate-700 p-6 shadow-sm">
          <h3 className="text-lg font-semibold">Requests by Team</h3>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1 mb-7">
            Distribution of requests across support teams
          </p>

          <div className="space-y-6">
            {teamData.map((team) => (
              <div key={team.name}>
                <div className="flex justify-between text-sm mb-2">
                  <span className="font-medium">{team.name}</span>
                  <span className="text-gray-500 dark:text-gray-400">{team.requests}</span>
                </div>

                <div className="w-full bg-[#F0ECF3] dark:bg-slate-700 rounded-full h-3">
                  <div
                    className="bg-[#604477] dark:bg-purple-400 h-3 rounded-full transition-all"
                    style={{ width: `${team.requests}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <p className="text-xs text-gray-400 text-center mt-8">
          Analytics based on aggregate data for the last 4 weeks.
        </p>
      </main>
    </div>
  );
}
