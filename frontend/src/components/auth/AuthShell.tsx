import type { ReactNode } from "react";
import { Link } from "react-router-dom";

export default function AuthShell({ children, title, description }: {
  children: ReactNode;
  title: string;
  description: string;
}) {
  return (
    <main className="grid min-h-screen bg-slate-950 lg:grid-cols-[1fr_1fr]">
      <section className="hidden flex-col justify-between bg-gradient-to-br from-blue-950 via-slate-900 to-slate-950 p-12 text-white lg:flex">
        <Link to="/" className="text-xl font-bold tracking-tight focus-visible:outline-white">ExpensePilot</Link>
        <div className="max-w-xl pb-10">
          <span className="mb-5 inline-flex rounded-full border border-blue-400/30 bg-blue-400/10 px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] text-blue-200">Clearer books, calmer days</span>
          <h1 className="text-5xl font-semibold leading-tight tracking-tight">A better view of your business spending.</h1>
          <p className="mt-5 max-w-md text-lg leading-8 text-slate-300">Keep expenses organized and understand where your money goes, one record at a time.</p>
        </div>
        <p className="text-sm text-slate-400">Secure expense management for small businesses.</p>
      </section>
      <section className="flex items-center justify-center bg-slate-50 px-4 py-12 sm:px-8">
        <div className="w-full max-w-md">
          <Link to="/" className="mb-8 inline-block text-lg font-bold tracking-tight text-slate-900 lg:hidden">ExpensePilot</Link>
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xl shadow-slate-900/5 sm:p-9">
            <h2 className="text-2xl font-semibold tracking-tight text-slate-950">{title}</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">{description}</p>
            <div className="mt-7">{children}</div>
          </div>
          <p className="mt-6 text-center text-xs text-slate-500">Your access token stays in memory. Refresh sessions use secure cookies.</p>
        </div>
      </section>
    </main>
  );
}
