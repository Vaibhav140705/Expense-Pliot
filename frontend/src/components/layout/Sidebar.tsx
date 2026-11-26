import {
  ChartNoAxesCombined,
  LayoutDashboard,
  ReceiptText,
  Repeat2,
  Settings2,
  UserRound,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink } from "react-router-dom";

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

const links = [
  { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
  { label: "Expenses", to: "/expenses", icon: ReceiptText },
  { label: "Recurring", to: "/recurring-expenses", icon: Repeat2 },
  { label: "Reports", to: "/reports", icon: ChartNoAxesCombined },
  { label: "Profile", to: "/profile", icon: UserRound },
  { label: "Settings", to: "/settings", icon: Settings2 },
];

function Sidebar({ open, onClose }: SidebarProps) {
  const [desktopViewport, setDesktopViewport] = useState(() =>
    typeof window !== "undefined" && window.matchMedia("(min-width: 768px)").matches,
  );

  useEffect(() => {
    const media = window.matchMedia("(min-width: 768px)");
    const syncViewport = () => setDesktopViewport(media.matches);
    syncViewport();
    media.addEventListener("change", syncViewport);
    return () => media.removeEventListener("change", syncViewport);
  }, []);

  const hiddenOnMobile = !desktopViewport && !open;

  return (
    <>
      {open && <button aria-label="Close navigation" onClick={onClose} className="fixed inset-0 z-40 bg-slate-950/40 md:hidden" />}
      <aside id="main-navigation-sidebar" aria-hidden={hiddenOnMobile} inert={hiddenOnMobile} className={`fixed inset-y-0 left-0 z-50 flex w-72 flex-col bg-slate-950 px-5 py-6 text-white shadow-2xl transition-transform md:translate-x-0 md:shadow-none ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="mb-10 flex items-center justify-between">
          <NavLink to="/dashboard" onClick={onClose} className="flex items-center gap-3 rounded-lg focus-visible:outline-2 focus-visible:outline-blue-400">
            <span className="grid size-10 place-items-center rounded-xl bg-blue-600 text-lg font-bold">E</span>
            <span className="text-lg font-semibold tracking-tight">ExpensePilot</span>
          </NavLink>
          <button type="button" onClick={onClose} aria-label="Close navigation" className="rounded-lg p-2 text-slate-300 hover:bg-slate-800 md:hidden"><X size={20} /></button>
        </div>
        <nav aria-label="Main navigation" className="flex-1">
          <p className="mb-3 px-3 text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">Workspace</p>
          <ul className="space-y-1.5">
            {links.slice(0, 2).map(({ label, to, icon: Icon }) => (
              <li key={to}><NavLink to={to} end onClick={onClose} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium transition ${isActive ? "bg-blue-600 text-white shadow-lg shadow-blue-950/30" : "text-slate-300 hover:bg-slate-800 hover:text-white"}`}><Icon size={19} aria-hidden="true" /><span>{label}</span></NavLink></li>
            ))}
            <li>
              <NavLink to="/receipts" end onClick={onClose} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium transition ${isActive ? "bg-blue-600 text-white shadow-lg shadow-blue-950/30" : "text-slate-300 hover:bg-slate-800 hover:text-white"}`}><ReceiptText size={19} aria-hidden="true" /><span>Receipts</span></NavLink>
            </li>
            {links.slice(2).map(({ label, to, icon: Icon }) => (
              <li key={to}><NavLink to={to} end onClick={onClose} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium transition ${isActive ? "bg-blue-600 text-white shadow-lg shadow-blue-950/30" : "text-slate-300 hover:bg-slate-800 hover:text-white"}`}><Icon size={19} aria-hidden="true" /><span className="flex-1">{label}</span></NavLink></li>
            ))}
          </ul>
        </nav>
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <p className="text-sm font-medium text-white">Built for clearer books</p>
          <p className="mt-1 text-xs leading-5 text-slate-400">ExpensePilot keeps your records organized and your next step in view.</p>
        </div>
      </aside>
    </>
  );
}

export default Sidebar;
