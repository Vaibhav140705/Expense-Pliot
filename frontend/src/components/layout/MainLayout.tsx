import { useEffect, useState, type ReactNode } from "react";
import Navbar from "./Navbar";
import Sidebar from "./Sidebar";

interface MainLayoutProps {
  children: ReactNode;
}

function MainLayout({ children }: MainLayoutProps) {
  const [mobileNavigationOpen, setMobileNavigationOpen] = useState(false);
  const closeNavigation = () => setMobileNavigationOpen(false);

  useEffect(() => {
    if (!mobileNavigationOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMobileNavigationOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileNavigationOpen]);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Sidebar open={mobileNavigationOpen} onClose={closeNavigation} />
      <div className="min-h-screen md:pl-72">
        <Navbar navigationOpen={mobileNavigationOpen} onMenuClick={() => setMobileNavigationOpen(true)} />
        <main id="main-content" className="mx-auto w-full max-w-[1440px] px-4 py-6 sm:px-7 sm:py-8 lg:px-10">
          {children}
        </main>
      </div>
    </div>
  );
}

export default MainLayout;
