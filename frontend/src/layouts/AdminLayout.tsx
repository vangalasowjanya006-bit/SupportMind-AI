import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  BookOpen,
  ExternalLink,
  Inbox,
  LayoutDashboard,
  LogOut,
  Menu,
  Users,
  X,
} from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
import { useAuth } from "../contexts/AuthContext";
import { cn } from "../lib/utils";

const ADMIN_NAV = [
  { to: "/admin", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/admin/cases", label: "Support Inbox", icon: Inbox, end: false },
  { to: "/admin/customers", label: "Customers", icon: Users, end: false },
  { to: "/admin/knowledge", label: "Knowledge Base", icon: BookOpen, end: false },
];

export function AdminLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const navContent = (
    <div className="flex h-full flex-col justify-between bg-[#0c1116]">
      <div>
        <div className="flex h-[68px] items-center justify-between border-b border-white/[0.08] px-5">
          <Link to="/admin">
            <BrandLogo />
          </Link>
          <button
            onClick={() => setSidebarOpen(false)}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-white/[0.06] lg:hidden"
            aria-label="Close menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="px-3.5 py-5">
          <p className="mb-2.5 px-3 text-[11px] font-semibold uppercase tracking-widest text-slate-500">
            Admin Console
          </p>
          <nav className="space-y-1">
            {ADMIN_NAV.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 rounded-lg px-3.5 py-2.5 text-sm font-medium transition",
                    isActive
                      ? "bg-cyan-500/12 text-cyan-300 ring-1 ring-inset ring-cyan-500/25"
                      : "text-slate-400 hover:bg-white/[0.05] hover:text-slate-100"
                  )
                }
              >
                <Icon className="h-[18px] w-[18px] shrink-0" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>
      </div>

      <div className="space-y-2 border-t border-white/[0.08] p-3.5">
        <Link
          to="/dashboard"
          className="flex items-center justify-between rounded-lg px-3.5 py-2 text-sm font-medium text-slate-400 transition hover:bg-white/[0.05] hover:text-slate-100"
        >
          <span>Customer Portal</span>
          <ExternalLink className="h-4 w-4" />
        </Link>
        <div className="flex items-center justify-between gap-2 rounded-lg border border-white/[0.08] bg-[#141b23] px-3 py-2.5">
          <div className="min-w-0">
            <div className="truncate text-sm font-medium text-slate-100">{user?.full_name}</div>
            <div className="truncate text-xs text-slate-400">{user?.email}</div>
          </div>
          <button
            onClick={handleLogout}
            title="Sign out"
            className="shrink-0 rounded-lg p-1.5 text-slate-400 transition hover:bg-white/[0.08] hover:text-rose-300"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#090c10] text-slate-100">
      <aside className="hidden w-[256px] shrink-0 border-r border-white/[0.08] lg:block">
        <div className="sticky top-0 h-screen">{navContent}</div>
      </aside>

      {sidebarOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70 backdrop-blur-sm" onClick={() => setSidebarOpen(false)} />
          <aside className="relative z-50 w-[256px] border-r border-white/[0.08] shadow-2xl">{navContent}</aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-white/[0.08] bg-[#090c10]/95 px-5 backdrop-blur lg:hidden">
          <button
            onClick={() => setSidebarOpen(true)}
            className="rounded-lg p-2 text-slate-300 hover:bg-white/[0.06]"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <BrandLogo />
          <div className="w-9" />
        </header>

        <main className="mx-auto w-full max-w-[1520px] flex-1 px-5 py-6 sm:px-7 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
