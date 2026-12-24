import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  Users,
  BriefcaseBusiness,
  WandSparkles,
  FileText,
  Activity,
  ShieldCheck,
  Settings,
  LogOut,
  Menu,
  X,
} from "lucide-react";

import { useAuth } from "../app/auth-context";

const userLinks = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/profiles", label: "My Profile", icon: Users },
  { to: "/jobs", label: "Job Descriptions", icon: BriefcaseBusiness },
  { to: "/generate", label: "Create Resume", icon: WandSparkles },
  { to: "/resumes", label: "My Resumes", icon: FileText },
];

const adminLinks = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/admin", label: "User Management", icon: Users },
  { to: "/admin/activity", label: "Generation Activity", icon: Activity },
  { to: "/admin/audit", label: "Audit Logs", icon: ShieldCheck },
  { to: "/monitoring", label: "Monitoring", icon: Activity },
  { to: "/health", label: "System Health", icon: Activity },
  { to: "/admin/settings", label: "Registration & Limits", icon: Settings },
];

export default function AppLayout() {
  const [open, setOpen] = useState(false);
  const { user } = useAuth();
  const navigate = useNavigate();
  const links = user?.role === "admin" ? adminLinks : userLinks;

  const handleLogout = () => {
    navigate("/logout");
  };

  return (
    <div className="min-h-screen bg-slate-50 lg:flex">
      <aside className={`${open ? "block" : "hidden"} fixed inset-y-0 left-0 z-40 w-72 bg-slate-950 text-white lg:block`}>
        <div className="flex h-16 items-center justify-between px-6 border-b border-slate-800">
          <span className="font-bold tracking-tight">ResumeForge AI</span>
          <button className="lg:hidden" onClick={() => setOpen(false)} aria-label="Close navigation">
            <X size={20} />
          </button>
        </div>
        <nav className="space-y-1 p-4">
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `focus-ring flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm ${
                  isActive ? "bg-indigo-600 text-white" : "text-slate-300 hover:bg-slate-900"
                }`
              }
              end={to === "/"}
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>
      {open && (
        <button
          aria-label="Close navigation overlay"
          className="fixed inset-0 z-30 bg-slate-950/40 lg:hidden"
          onClick={() => setOpen(false)}
        />
      )}
      <div className="flex min-h-screen flex-1 flex-col lg:ml-72">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6">
          <button className="focus-ring rounded-md p-2 lg:hidden" onClick={() => setOpen(true)} aria-label="Open navigation">
            <Menu size={22} />
          </button>
          <div className="ml-auto flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-sm font-semibold text-slate-900">{user?.full_name}</p>
              <p className="text-xs text-slate-500">{user?.email}</p>
            </div>
            <button onClick={handleLogout} className="focus-ring flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
              <LogOut size={16} />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        </header>
        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
