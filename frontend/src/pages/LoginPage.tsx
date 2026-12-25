import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { Lock, Mail, ShieldCheck } from "lucide-react";
import { useAuthStore } from "@/store/authStore.ts";

export default function LoginPage() {
  const { login, loading } = useAuthStore();
  const navigate = useNavigate();
  const [email, setEmail] = useState("faculty@ubdtce.ac.in");
  const [password, setPassword] = useState("");

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const user = await login(email, password);
      toast.success(`Welcome, ${user.full_name}`);
      if (user.role === "admin") navigate("/admin");
      else if (user.role === "hod") navigate("/hod");
      else navigate("/faculty");
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Invalid credentials");
    }
  };

  const quickFill = (roleEmail: string, rolePass: string) => {
    setEmail(roleEmail);
    setPassword(rolePass);
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-gradient-to-br from-slate-100 via-blue-50 to-slate-200 p-4">
      <div className="w-full max-w-md overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl">
        {/* UBDTCE Institutional Header */}
        <div className="bg-[#0F2647] px-6 py-5 text-white">
          <div className="flex items-center justify-between gap-3">
            <img
              src="/api/branding/logo/left"
              alt="VTU Logo"
              className="h-12 w-12 rounded-full bg-white p-0.5 object-contain"
            />
            <div className="text-center flex-1">
              <p className="text-sm font-bold leading-snug">
                University B.D.T. College of Engineering
              </p>
              <p className="text-[11px] text-blue-200">Davangere-577004, Karnataka</p>
              <p className="mt-1 text-[10px] font-semibold uppercase tracking-wider text-amber-300">
                Dept. of Master of Computer Applications
              </p>
            </div>
            <img
              src="/api/branding/logo/right"
              alt="UBDTCE Seal"
              className="h-12 w-12 rounded-full bg-white p-0.5 object-contain"
            />
          </div>
        </div>

        <div className="p-6">
          <div className="mb-5 text-center">
            <h1 className="text-xl font-bold text-slate-900">AI-ADGMS Portal</h1>
            <p className="mt-1 text-xs text-slate-500">
              AI-Powered Academic Document Generation &amp; Management System
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Email or Username</label>
              <div className="relative">
                <Mail className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                  placeholder="faculty@ubdtce.ac.in"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Password</label>
              <div className="relative">
                <Lock className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                  placeholder="Enter password"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#0F2647] py-2.5 text-sm font-semibold text-white transition hover:bg-blue-800 disabled:opacity-60"
            >
              <ShieldCheck className="h-4 w-4" />
              {loading ? "Signing in..." : "Sign In"}
            </button>
          </form>

          <div className="mt-5 rounded-lg border border-slate-200 bg-slate-50 p-3">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Quick Demo Role Accounts
            </p>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => quickFill("admin@ubdtce.ac.in", "Admin@123")}
                className="rounded border border-slate-300 bg-white py-1.5 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
              >
                Admin
              </button>
              <button
                type="button"
                onClick={() => quickFill("faculty@ubdtce.ac.in", "Faculty@123")}
                className="rounded border border-slate-300 bg-white py-1.5 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
              >
                Faculty
              </button>
              <button
                type="button"
                onClick={() => quickFill("hod@ubdtce.ac.in", "Hod@123")}
                className="rounded border border-slate-300 bg-white py-1.5 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
              >
                HOD
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
