import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Calendar,
  CheckCircle2,
  Clock,
  FilePlus2,
  FileStack,
  FolderOpen,
  Users,
} from "lucide-react";
import { api } from "@/services/api.ts";
import { useAuthStore } from "@/store/authStore.ts";
import type { CourseFile, DashboardStats } from "@/types/index.ts";
import { StatusBadge } from "@/components/StatusBadge.tsx";

export default function DashboardPage() {
  const { user } = useAuthStore();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [files, setFiles] = useState<CourseFile[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.get<DashboardStats>("/reports/dashboard"), api.get<CourseFile[]>("/course-files")])
      .then(([s, f]) => {
        setStats(s.data);
        setFiles(f.data.slice(0, 6));
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="py-16 text-center text-sm text-slate-500">Loading live dashboard metrics...</div>;
  }

  const chartData = [
    { name: "Draft", count: stats?.draft || 0 },
    { name: "Submitted", count: stats?.submitted || 0 },
    { name: "Review", count: stats?.under_review || 0 },
    { name: "Changes", count: stats?.changes_requested || 0 },
    { name: "Approved", count: stats?.approved || 0 },
    { name: "Rejected", count: stats?.rejected || 0 },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Welcome back, {user?.full_name}</h2>
          <p className="text-sm text-slate-500">
            Live Course File generation, approval status, and institutional template metrics.
          </p>
        </div>
        <div className="flex gap-2">
          {user?.role !== "hod" && (
            <Link
              to="/course-files/new"
              className="inline-flex items-center gap-2 rounded-lg bg-[#0F2647] px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
            >
              <FilePlus2 className="h-4 w-4" />
              New Course File
            </Link>
          )}
          <Link
            to="/course-files"
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            <FolderOpen className="h-4 w-4" />
            View All Files
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-sm text-slate-500">
            <span>Course Files</span>
            <FolderOpen className="h-4 w-4 text-blue-600" />
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900">{stats?.total_course_files ?? 0}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-sm text-slate-500">
            <span>Pending Review</span>
            <Clock className="h-4 w-4 text-amber-600" />
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900">
            {(stats?.submitted || 0) + (stats?.under_review || 0)}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-sm text-slate-500">
            <span>Approved</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900">{stats?.approved ?? 0}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-sm text-slate-500">
            <span>{user?.role === "admin" ? "Active Users" : "Master Templates"}</span>
            {user?.role === "admin" ? (
              <Users className="h-4 w-4 text-indigo-600" />
            ) : (
              <FileStack className="h-4 w-4 text-indigo-600" />
            )}
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900">
            {user?.role === "admin" ? (stats?.total_users ?? 0) : (stats?.total_templates ?? 0)}
          </p>
        </div>
      </div>

      {/* Chart + Recent Files */}
      <div className="grid gap-6 lg:grid-cols-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <h3 className="mb-4 text-sm font-bold text-slate-800">Workflow Status Breakdown</h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-3">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-800">Recent Course Files</h3>
            <span className="inline-flex items-center gap-1 text-xs text-slate-500">
              <Calendar className="h-3.5 w-3.5" />
              {stats?.total_calendars || 0} active calendar(s)
            </span>
          </div>
          {files.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-300 p-8 text-center">
              <p className="text-sm font-medium text-slate-700">No course files created yet</p>
              <p className="mt-1 text-xs text-slate-500">
                Create a Course File, enter details once, upload your syllabus &amp; student list, and generate all 19 sections automatically.
              </p>
              {user?.role !== "hod" && (
                <Link
                  to="/course-files/new"
                  className="mt-4 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
                >
                  <FilePlus2 className="h-3.5 w-3.5" />
                  Create First Course File
                </Link>
              )}
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {files.map((cf) => (
                <Link
                  key={cf.id}
                  to={`/course-files/${cf.id}`}
                  className="flex items-center justify-between py-3 hover:bg-slate-50 px-2 rounded-lg transition"
                >
                  <div className="min-w-0 pr-3">
                    <p className="truncate text-sm font-semibold text-slate-900">{cf.title}</p>
                    <p className="text-xs text-slate-500">
                      {cf.faculty_name} • {cf.semester} {cf.section} •{" "}
                      {cf.ready_sections_count ?? 0}/{cf.total_sections_count ?? 20} ready
                    </p>
                  </div>
                  <StatusBadge value={cf.status} />
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
