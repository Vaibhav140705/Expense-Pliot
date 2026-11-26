import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Menu, UserRound } from "lucide-react";
import toast from "react-hot-toast";
import { useAuth } from "../../auth/useAuth";

const titles: Record<string, string> = {
  "/dashboard": "Dashboard",
  "/expenses": "Expenses",
  "/expenses/new": "Add expense",
  "/reports": "Reports",
  "/profile": "Profile",
  "/settings": "Settings",
};

function Navbar({ onMenuClick, navigationOpen }: { onMenuClick: () => void; navigationOpen: boolean }) {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [signingOut, setSigningOut] = useState(false);
  const title = pathname.includes("/edit") ? "Edit expense" : titles[pathname] || "ExpensePilot";

  const handleSignOut = async () => {
    setSigningOut(true);
    try {
      await signOut();
      toast.success("You have signed out.");
    } catch {
      toast.error("Signed out on this device, but server session revocation could not be confirmed.");
    } finally {
      setSigningOut(false);
      navigate("/login", { replace: true });
    }
  };

  return (
    <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-7">
      <div className="flex min-w-0 items-center gap-3">
        <button type="button" onClick={onMenuClick} aria-label="Open navigation" aria-controls="main-navigation-sidebar" aria-expanded={navigationOpen} className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-blue-600 md:hidden"><Menu size={21} /></button>
        <div>
          <h1 className="truncate text-base font-semibold text-slate-900 sm:text-lg">{title}</h1>
          <p className="hidden text-xs text-slate-500 sm:block">Your business spending, in focus.</p>
        </div>
      </div>
      <details className="group relative">
        <summary className="flex cursor-pointer list-none items-center gap-2 rounded-xl px-2 py-1.5 outline-none hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-blue-600">
          <span className="grid size-9 place-items-center rounded-full bg-blue-100 text-sm font-semibold text-blue-800" aria-hidden="true">{user?.name.trim().charAt(0).toUpperCase() || <UserRound size={17} />}</span>
          <span className="hidden max-w-36 text-left sm:block"><span className="block truncate text-sm font-medium text-slate-800">{user?.name}</span><span className="block truncate text-xs text-slate-500">{user?.email}</span></span>
          <span className="sr-only">Account menu</span>
        </summary>
        <div className="absolute right-0 mt-2 w-60 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl shadow-slate-900/10">
          <div className="border-b border-slate-100 px-3 py-2 sm:hidden"><p className="truncate text-sm font-semibold text-slate-900">{user?.name}</p><p className="truncate text-xs text-slate-500">{user?.email}</p></div>
          <Link to="/profile" className="block rounded-lg px-3 py-2.5 text-sm text-slate-700 hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-blue-600">Profile</Link>
          <Link to="/settings" className="block rounded-lg px-3 py-2.5 text-sm text-slate-700 hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-blue-600">Settings</Link>
          <button type="button" disabled={signingOut} onClick={() => void handleSignOut()} className="w-full rounded-lg px-3 py-2.5 text-left text-sm font-medium text-red-700 hover:bg-red-50 focus-visible:outline-2 focus-visible:outline-red-600 disabled:opacity-60">{signingOut ? "Signing out…" : "Sign out"}</button>
        </div>
      </details>
    </header>
  );
}

export default Navbar;
