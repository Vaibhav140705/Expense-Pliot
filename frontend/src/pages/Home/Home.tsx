import { ArrowRight, ShieldCheck, TrendingUp, WalletCards } from "lucide-react";
import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../../auth/useAuth";
import AuthStatus from "../../components/auth/AuthStatus";

function Home() {
  const { user, loading } = useAuth();
  if (loading) return <AuthStatus />;
  if (user) return <Navigate to="/dashboard" replace />;

  return (
    <main className="min-h-screen overflow-hidden bg-slate-950 text-white">
      <header className="mx-auto flex max-w-7xl items-center justify-between px-5 py-5 sm:px-8"><Link to="/" className="flex items-center gap-3 text-lg font-semibold tracking-tight"><span className="grid size-10 place-items-center rounded-xl bg-blue-600 font-bold">E</span>ExpensePilot</Link><nav aria-label="Account navigation" className="flex items-center gap-3"><Link to="/login" className="rounded-lg px-3 py-2 text-sm font-medium text-slate-300 hover:text-white">Sign in</Link><Link to="/register" className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-500">Get started</Link></nav></header>
      <section className="relative mx-auto grid max-w-7xl items-center gap-14 px-5 pb-20 pt-16 sm:px-8 sm:pt-24 lg:grid-cols-[1.1fr_0.9fr] lg:pb-28">
        <div className="pointer-events-none absolute -left-48 top-12 size-[32rem] rounded-full bg-blue-600/15 blur-3xl" aria-hidden="true" />
        <div className="relative"><span className="inline-flex rounded-full border border-blue-400/30 bg-blue-400/10 px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] text-blue-200">Expense clarity for small business</span><h1 className="mt-7 max-w-3xl text-4xl font-semibold leading-tight tracking-tight sm:text-6xl">Make every business expense easier to understand.</h1><p className="mt-6 max-w-xl text-base leading-7 text-slate-300 sm:text-lg">Keep your records together, review your spending, and stay ready for what’s next.</p><div className="mt-8 flex flex-col gap-3 sm:flex-row"><Link to="/register" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 font-semibold text-white hover:bg-blue-500">Create your account<ArrowRight size={18} aria-hidden="true" /></Link><Link to="/login" className="inline-flex min-h-12 items-center justify-center rounded-xl border border-slate-700 px-5 font-semibold text-slate-100 hover:bg-slate-900">Sign in</Link></div><p className="mt-4 text-xs leading-5 text-slate-400">A focused bookkeeping workspace for micro-businesses.</p></div>
        <div className="relative rounded-3xl border border-slate-700/80 bg-slate-900/80 p-5 shadow-2xl shadow-blue-950/30 sm:p-7" aria-label="Product overview">
          <div className="flex items-start justify-between border-b border-slate-800 pb-5"><div><p className="text-sm font-medium text-slate-300">Workspace overview</p><p className="mt-1 text-xs text-slate-500">Your records, in one place</p></div><span className="rounded-lg bg-emerald-400/10 px-2.5 py-1 text-xs font-medium text-emerald-300">Private by account</span></div>
          <div className="mt-5 grid gap-3 sm:grid-cols-2"><div className="rounded-2xl bg-slate-800/70 p-4"><WalletCards size={19} className="text-blue-300" aria-hidden="true" /><p className="mt-4 text-xs text-slate-400">Expense records</p><p className="mt-1 text-lg font-semibold">Organized</p></div><div className="rounded-2xl bg-slate-800/70 p-4"><TrendingUp size={19} className="text-violet-300" aria-hidden="true" /><p className="mt-4 text-xs text-slate-400">Spending overview</p><p className="mt-1 text-lg font-semibold">Connected to your data</p></div></div>
          <div className="mt-3 flex items-center gap-3 rounded-2xl border border-slate-800 p-4"><ShieldCheck size={20} className="shrink-0 text-emerald-300" aria-hidden="true" /><p className="text-sm leading-6 text-slate-300">Private expense records with secure sign-in and session controls.</p></div>
          <p className="mt-4 text-center text-xs text-slate-500">Expenses, receipt review and reports stay connected to your records.</p>
        </div>
      </section>
      <footer className="border-t border-slate-800 px-5 py-6 text-center text-xs text-slate-500">ExpensePilot · Expense intelligence for micro-businesses</footer>
    </main>
  );
}

export default Home;
