import { useEffect, useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import {
  BarChart3,
  Briefcase,
  GitCompare,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Users,
  X,
} from "lucide-react";
import { api } from "../api/client";
import type { AuthUser, HealthResponse } from "../types";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/jobs", label: "Jobs", icon: Briefcase, end: false },
  { to: "/upload", label: "Upload", icon: UploadCloud, end: false },
  { to: "/candidates", label: "Candidates", icon: Users, end: false },
  { to: "/compare", label: "Compare", icon: GitCompare, end: false },
  { to: "/analytics", label: "Analytics", icon: BarChart3, end: false },
];

export function AppLayout({
  user,
  onLogout,
}: {
  user: AuthUser | null;
  onLogout: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    let active = true;
    api
      .getHealth()
      .then((res) => {
        if (active) {
          setHealth(res);
          setOffline(false);
        }
      })
      .catch(() => {
        if (active) setOffline(true);
      });
    return () => {
      active = false;
    };
  }, []);

  const modeBadge = offline ? (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-medium text-red-700">
      <span className="h-2 w-2 rounded-full bg-red-500" />
      <span className="hidden sm:inline">Backend offline</span>
      <span className="sm:hidden">Offline</span>
    </span>
  ) : health?.demo_mode ? (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800"
      title="Add GEMINI_API_KEY in .env to switch to live Google Gemini AI"
    >
      <span className="h-2 w-2 rounded-full bg-amber-500" />
      <span className="hidden xl:inline">Demo Mode (No Key)</span>
      <span className="xl:hidden">Demo</span>
    </span>
  ) : health ? (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700">
      <span className="h-2 w-2 rounded-full bg-emerald-500" />
      <span className="hidden xl:inline">Gemini AI Connected</span>
      <span className="xl:hidden">Gemini</span>
    </span>
  ) : null;

  return (
    <div className="flex min-h-screen flex-col bg-[#F7F8FA]">
      {/* Shared Top Navigation Bar */}
      <header className="sticky top-0 z-30 border-b border-[#1E2A5A]/15 bg-[#1E2A5A] text-white shadow-sm">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
          {/* Brand */}
          <Link to="/" className="flex shrink-0 items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#6C5CE7] shadow-sm">
              <Sparkles className="h-5 w-5 text-white" />
            </div>
            <div className="leading-tight">
              <p className="text-sm font-bold tracking-tight sm:text-base">
                HireWise AI
              </p>
              <p className="hidden text-[10px] text-slate-300 sm:block">
                Smart Screening
              </p>
            </div>
          </Link>

          {/* Desktop Navigation Links */}
          <nav className="hidden items-center gap-1 lg:flex" aria-label="Main navigation">
            {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                    isActive
                      ? "bg-[#6C5CE7] text-white shadow-sm"
                      : "text-slate-200 hover:bg-white/10 hover:text-white"
                  }`
                }
              >
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>

          {/* Right Controls: Mode Badge + Auth + Mobile Toggle */}
          <div className="flex items-center gap-2">
            {modeBadge}

            {user ? (
              <div className="hidden items-center gap-2 rounded-full bg-white/10 py-1 pl-3 pr-1.5 text-xs sm:flex">
                <span className="max-w-[120px] truncate font-medium text-white">
                  {user.full_name}
                </span>
                <button
                  onClick={onLogout}
                  className="inline-flex items-center gap-1 rounded-full bg-white px-2 py-0.5 text-[11px] font-medium text-[#1E2A5A] hover:bg-red-50 hover:text-red-600"
                  title="Sign out"
                >
                  <LogOut className="h-3 w-3" />
                  <span>Logout</span>
                </button>
              </div>
            ) : (
              <Link
                to="/login"
                className="hidden items-center gap-1.5 rounded-full bg-white px-3 py-1.5 text-xs font-semibold text-[#1E2A5A] transition-colors hover:bg-slate-100 sm:inline-flex"
              >
                <LogIn className="h-3.5 w-3.5 text-[#6C5CE7]" />
                <span>Sign In</span>
              </Link>
            )}

            <button
              onClick={() => setMenuOpen((prev) => !prev)}
              className="rounded-lg p-2 text-slate-200 hover:bg-white/10 lg:hidden"
              aria-label={menuOpen ? "Close navigation" : "Open navigation"}
            >
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Dropdown Menu */}
        {menuOpen && (
          <nav
            className="border-t border-white/10 bg-[#1E2A5A] px-4 py-3 lg:hidden"
            aria-label="Mobile navigation"
          >
            <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
              {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium ${
                      isActive
                        ? "bg-[#6C5CE7] text-white"
                        : "text-slate-200 hover:bg-white/10"
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </div>
            <div className="mt-3 flex items-center justify-between border-t border-white/10 pt-3 sm:hidden">
              {user ? (
                <>
                  <span className="text-xs text-slate-200">{user.full_name}</span>
                  <button
                    onClick={() => {
                      setMenuOpen(false);
                      onLogout();
                    }}
                    className="inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 text-xs font-medium text-[#1E2A5A]"
                  >
                    <LogOut className="h-3 w-3" />
                    Logout
                  </button>
                </>
              ) : (
                <Link
                  to="/login"
                  onClick={() => setMenuOpen(false)}
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-white px-3 py-2 text-xs font-semibold text-[#1E2A5A]"
                >
                  <LogIn className="h-3.5 w-3.5 text-[#6C5CE7]" />
                  Sign In / Register
                </Link>
              )}
            </div>
          </nav>
        )}
      </header>

      {/* Main Content */}
      <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 lg:p-8">
        <Outlet />
      </main>

      {/* Footer Oversight Notice */}
      <footer className="border-t border-slate-200/80 bg-white px-4 py-3 text-center text-xs text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <ShieldCheck className="h-3.5 w-3.5 text-[#6C5CE7]" />
          AI assists screening. Protected traits never affect scores. A human recruiter makes the final decision.
        </span>
      </footer>
    </div>
  );
}
