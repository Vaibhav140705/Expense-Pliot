import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { useAuth } from "../../auth/useAuth";

function DashboardHeader() {
  const { user } = useAuth();
  const today = new Intl.DateTimeFormat(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(new Date());
  return (
    <div className="flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
      <div>
        <p className="text-sm font-semibold text-blue-700">{today}</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">Good to see you, {user?.name.split(" ")[0]}.</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600 sm:text-base">Here’s a current view of the expense records in your workspace.</p>
      </div>
      <Link to="/expenses/new" className="inline-flex min-h-11 items-center justify-center gap-2 self-start rounded-xl bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-800 focus-visible:outline-offset-2 sm:self-auto"><Plus size={18} aria-hidden="true" />Add expense</Link>
    </div>
  );
}

export default DashboardHeader;
