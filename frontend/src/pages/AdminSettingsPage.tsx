import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { ShieldCheck } from "lucide-react";
import { api } from "@/services/api.ts";
import { useAuthStore } from "@/store/authStore.ts";

export default function AdminSettingsPage() {
  const { user } = useAuthStore();
  const [settings, setSettings] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);

  useEffect(() => {
    api.get("/reports/settings").then((r) => setSettings(r.data.settings || []));
    api.get("/reports/audit-logs?limit=50").then((r) => setLogs(r.data)).catch(() => {});
  }, []);

  const save = async (key: string, value: string) => {
    try {
      await api.put(`/reports/settings/${key}`, { value });
      toast.success(`Updated ${key}`);
    } catch {
      toast.error("Failed to save setting");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Institutional Settings &amp; Audit Logs</h2>
        <p className="text-xs text-slate-500">Global UBDTCE settings and immutable system audit trail.</p>
      </div>

      {user?.role === "admin" && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h3 className="text-sm font-bold text-slate-900">System Configuration</h3>
          {settings.map((s) => (
            <div key={s.key} className="grid gap-2 sm:grid-cols-4 items-center border-b border-slate-100 pb-2">
              <div>
                <p className="text-xs font-bold text-slate-800">{s.key}</p>
                <p className="text-[11px] text-slate-500">{s.description}</p>
              </div>
              <input
                defaultValue={s.value}
                onBlur={(e) => { if (e.target.value !== s.value) save(s.key, e.target.value); }}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs sm:col-span-3"
              />
            </div>
          ))}
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
          <ShieldCheck className="h-4 w-4 text-blue-600" /> Recent Audit Logs
        </h3>
        <div className="max-h-96 overflow-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50">
              <tr>
                <th className="px-3 py-2 text-left">Action</th>
                <th className="px-3 py-2 text-left">Actor</th>
                <th className="px-3 py-2 text-left">Entity</th>
                <th className="px-3 py-2 text-left">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="px-3 py-2 font-semibold text-slate-800">{l.action}</td>
                  <td className="px-3 py-2 text-slate-600">{l.actor_email || "system"} ({l.actor_role})</td>
                  <td className="px-3 py-2 text-slate-500">{l.entity_type} #{l.entity_id}</td>
                  <td className="px-3 py-2 text-slate-500 font-mono">{l.created_at?.slice(0, 19).replace("T", " ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
