import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Bell,
  Bot,
  FilePlus2,
  FileText,
  Home,
  LogOut,
  Menu,
  Shield,
  User,
  X,
} from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
import { useAuth } from "../contexts/AuthContext";
import { cn } from "../lib/utils";
import { api } from "../services/api";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: Home, end: true },
  { to: "/cases", label: "My Support Cases", icon: FileText, end: false },
  { to: "/assistant", label: "AI Assistant", icon: Bot, end: false },
  { to: "/notifications", label: "Notifications", icon: Bell, end: false },
  { to: "/profile", label: "My Profile", icon: User, end: false },
];

export function CustomerLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    let active = true;
    const loadUnread = () => {
      api
        .listNotifications()
        .then((items) => {
          if (active) setUnreadCount(items.filter((n) => !n.is_read).length);
        })
        .catch(() => {});
    };
    loadUnread();
    const onChanged = () => loadUnread();
    window.addEventListener("eas:notifications-changed", onChanged);
    const timer = window.setInterval(loadUnread, 30000);
    return () => {
      active = false;
      window.removeEventListener("eas:notifications-changed", onChanged);
      window.clearInterval(timer);
    };
  }, []);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-[#090c10] text-slate-100">
      <header className="sticky top-0 z-30 border-b border-white/[0.08] bg-[#090c10]/95 backdrop-blur">
        <div className="mx-auto flex h-[68px] max-w-[1440px] items-center justify-between gap-6 px-5 sm:px-8">
          <div className="flex items-center gap-7">
            <Link to="/dashboard">
              <BrandLogo />
            </Link>
            <nav className="hidden items-center gap-1 lg:flex">
              {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  className={({ isActive }) =>
                    cn(
                      "inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition whitespace-nowrap",
                      isActive
                        ? "bg-cyan-500/12 text-cyan-300 ring-1 ring-inset ring-cyan-500/25"
                        : "text-slate-400 hover:bg-white/[0.05] hover:text-slate-100"
                    )
                  }
                >
                  <Icon className="h-4 w-4" />
                  <span>{label}</span>
                  {to === "/notifications" && unreadCount > 0 && (
                    <span className="ml-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-cyan-500 px-1.5 text-[11px] font-bold text-[#061217]">
                      {unreadCount}
                    </span>
                  )}
                </NavLink>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-2.5">
            <Link
              to="/cases/new"
              className="hidden items-center gap-2 rounded-lg bg-cyan-600 px-3.5 py-2 text-sm font-semibold text-white transition hover:bg-cyan-500 sm:inline-flex whitespace-nowrap"
            >
              <FilePlus2 className="h-4 w-4" />
              New Case
            </Link>

            {user?.role === "admin" && (
              <Link
                to="/admin"
                className="hidden items-center gap-1.5 rounded-lg border border-violet-500/30 bg-violet-500/15 px-3 py-2 text-sm font-medium text-violet-200 transition hover:bg-violet-500/25 sm:inline-flex"
              >
                <Shield className="h-4 w-4" />
                Admin
              </Link>
            )}

            <div className="hidden items-center gap-2.5 border-l border-white/[0.08] pl-3 sm:flex">
              <div className="flex h-8 w-8 items-center justify-center rounded-full border border-white/[0.12] bg-[#151c24] text-xs font-semibold text-cyan-300">
                {user?.full_name?.[0]?.toUpperCase() || "U"}
              </div>
              <div className="leading-tight">
                <div className="text-sm font-medium text-slate-200">{user?.full_name}</div>
                <div className="font-mono text-xs text-slate-500">
                  {user?.customer_id || user?.role}
                </div>
              </div>
            </div>

            <button
              onClick={handleLogout}
              title="Sign out"
              className="hidden rounded-lg p-2 text-slate-400 transition hover:bg-white/[0.06] hover:text-rose-300 sm:inline-flex"
            >
              <LogOut className="h-4 w-4" />
            </button>

            <button
              onClick={() => setMobileOpen((prev) => !prev)}
              className="rounded-lg p-2 text-slate-300 hover:bg-white/[0.06] lg:hidden"
              aria-label="Toggle menu"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {mobileOpen && (
          <div className="border-t border-white/[0.08] bg-[#10151b] px-5 py-4 lg:hidden">
            <nav className="flex flex-col gap-1">
              {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center justify-between rounded-lg px-3.5 py-2.5 text-sm font-medium",
                      isActive
                        ? "bg-cyan-500/12 text-cyan-300"
                        : "text-slate-300 hover:bg-white/[0.05]"
                    )
                  }
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="h-4 w-4" />
                    {label}
                  </span>
                  {to === "/notifications" && unreadCount > 0 && (
                    <span className="rounded-full bg-cyan-500 px-2 py-0.5 text-xs font-bold text-[#061217]">
                      {unreadCount}
                    </span>
                  )}
                </NavLink>
              ))}
              <Link
                to="/cases/new"
                onClick={() => setMobileOpen(false)}
                className="flex items-center gap-2.5 rounded-lg px-3.5 py-2.5 text-sm font-semibold text-cyan-300"
              >
                <FilePlus2 className="h-4 w-4" />
                Create Support Case
              </Link>
              {user?.role === "admin" && (
                <Link
                  to="/admin"
                  onClick={() => setMobileOpen(false)}
                  className="flex items-center gap-2.5 rounded-lg px-3.5 py-2.5 text-sm font-medium text-violet-300"
                >
                  <Shield className="h-4 w-4" />
                  Admin Portal
                </Link>
              )}
              <button
                onClick={handleLogout}
                className="flex items-center gap-2.5 rounded-lg px-3.5 py-2.5 text-left text-sm font-medium text-rose-400"
              >
                <LogOut className="h-4 w-4" />
                Sign out
              </button>
            </nav>
          </div>
        )}
      </header>

      <main className="mx-auto max-w-[1440px] px-5 py-6 sm:px-8">
        <Outlet />
      </main>
    </div>
  );
}
