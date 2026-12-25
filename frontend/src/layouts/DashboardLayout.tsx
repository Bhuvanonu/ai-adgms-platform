import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Calendar,
  CheckSquare,
  FilePlus2,
  FileStack,
  FolderOpen,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  Upload,
  Users,
  X,
} from "lucide-react";
import { useAuthStore } from "@/store/authStore.ts";
import { cn } from "@/utils/cn.ts";

interface NavItem {
  label: string;
  to: string;
  icon: any;
}

const NAV_BY_ROLE: Record<string, NavItem[]> = {
  admin: [
    { label: "Dashboard", to: "/admin", icon: LayoutDashboard },
    { label: "User Management", to: "/admin/users", icon: Users },
    { label: "Master Templates", to: "/admin/templates", icon: FileStack },
    { label: "Academic Calendar", to: "/admin/calendar", icon: Calendar },
    { label: "All Course Files", to: "/course-files", icon: FolderOpen },
    { label: "Audit & Settings", to: "/admin/settings", icon: Settings },
  ],
  faculty: [
    { label: "Dashboard", to: "/faculty", icon: LayoutDashboard },
    { label: "My Course Files", to: "/course-files", icon: FolderOpen },
    { label: "New Course File", to: "/course-files/new", icon: FilePlus2 },
    { label: "Uploaded Files", to: "/uploads", icon: Upload },
  ],
  hod: [
    { label: "Dashboard", to: "/hod", icon: LayoutDashboard },
    { label: "Review Queue", to: "/hod/queue", icon: CheckSquare },
    { label: "All Course Files", to: "/course-files", icon: FolderOpen },
    { label: "Audit Logs", to: "/admin/settings", icon: ShieldCheck },
  ],
};

export default function DashboardLayout() {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const items = NAV_BY_ROLE[user?.role || "faculty"] || NAV_BY_ROLE.faculty;

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-[#0F2647] text-white transition-transform lg:static lg:translate-x-0",
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-4 py-4">
          <div className="flex items-center gap-2.5">
            <img
              src="/api/branding/logo/left"
              alt="UBDTCE"
              className="h-9 w-9 rounded-full bg-white p-0.5 object-contain"
            />
            <div>
              <p className="text-sm font-bold leading-tight tracking-wide">AI-ADGMS</p>
              <p className="text-[10px] text-blue-200">UBDTCE • MCA Dept</p>
            </div>
          </div>
          <button className="lg:hidden" onClick={() => setSidebarOpen(false)}>
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {items.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/admin" || item.to === "/faculty" || item.to === "/hod" || item.to === "/course-files"}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-blue-600 text-white shadow-sm"
                      : "text-slate-200 hover:bg-white/10 hover:text-white"
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-white/10 p-4">
          <div className="mb-3 rounded-lg bg-white/10 p-2.5">
            <p className="truncate text-sm font-semibold">{user?.full_name}</p>
            <p className="truncate text-xs text-blue-200">{user?.email}</p>
            <span className="mt-1.5 inline-block rounded bg-blue-500/30 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-blue-100">
              {user?.role}
            </span>
          </div>
          <button
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-white/20 px-3 py-2 text-sm font-medium text-slate-100 hover:bg-white/10"
          >
            <LogOut className="h-4 w-4" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 lg:px-6 shadow-sm">
          <div className="flex items-center gap-3">
            <button
              className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-sm font-bold text-[#0F2647] sm:text-base">
                University B.D.T. College of Engineering, Davangere
              </h1>
              <p className="text-[11px] text-slate-500">
                Department of Master of Computer Applications — Institutional Course File System
              </p>
            </div>
          </div>
          <img
            src="/api/branding/logo/right"
            alt="UBDTCE Seal"
            className="hidden h-10 w-10 object-contain sm:block"
          />
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
