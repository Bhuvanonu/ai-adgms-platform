import { FormEvent, useEffect, useState } from "react";
import toast from "react-hot-toast";
import { Plus, Trash2, UserCheck, UserX } from "lucide-react";
import { api } from "@/services/api.ts";
import type { User } from "@/types/index.ts";

export default function AdminUsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [form, setForm] = useState({ email: "", username: "", full_name: "", password: "", role: "faculty", employee_id: "", department: "MCA" });
  const [showForm, setShowForm] = useState(false);

  const load = () => {
    api.get<User[]>("/users").then((r) => setUsers(r.data)).catch(() => toast.error("Failed to load users"));
  };
  useEffect(() => { load(); }, []);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/users", form);
      toast.success("User created!");
      setForm({ email: "", username: "", full_name: "", password: "", role: "faculty", employee_id: "", department: "MCA" });
      setShowForm(false);
      load();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Could not create user");
    }
  };

  const toggleActive = async (u: User) => {
    await api.patch(`/users/${u.id}`, { is_active: !u.is_active });
    toast.success(`${u.full_name} ${u.is_active ? "disabled" : "enabled"}`);
    load();
  };

  const del = async (u: User) => {
    if (!confirm(`Deactivate and delete ${u.full_name}?`)) return;
    try {
      await api.delete(`/users/${u.id}`);
      toast.success("User removed");
      load();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Delete failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">User &amp; Faculty Management</h2>
          <p className="text-xs text-slate-500">Create and manage Admin, Faculty, and HOD accounts with RBAC permissions.</p>
        </div>
        <button onClick={() => setShowForm(!showForm)} className="inline-flex items-center gap-1.5 rounded-lg bg-[#0F2647] px-4 py-2 text-xs font-semibold text-white">
          <Plus className="h-4 w-4" /> Add Account
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="grid gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:grid-cols-3">
          <input required placeholder="Full Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <input required type="email" placeholder="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <input required placeholder="Username" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <input required type="password" minLength={6} placeholder="Password (min 6 chars)" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-2 text-sm">
            <option value="faculty">Faculty</option>
            <option value="hod">HOD / Reviewer</option>
            <option value="admin">Admin</option>
          </select>
          <input placeholder="Employee ID" value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <div className="sm:col-span-3 flex justify-end gap-2">
            <button type="button" onClick={() => setShowForm(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold">Cancel</button>
            <button type="submit" className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white">Create User</button>
          </div>
        </form>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Email</th>
              <th className="px-4 py-3">Role</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="px-4 py-3 font-semibold">{u.full_name}<div className="text-xs font-normal text-slate-500">{u.employee_id || u.username}</div></td>
                <td className="px-4 py-3 text-slate-600">{u.email}</td>
                <td className="px-4 py-3 uppercase text-xs font-bold text-blue-700">{u.role}</td>
                <td className="px-4 py-3"><span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${u.is_active ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>{u.is_active ? "Active" : "Disabled"}</span></td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button onClick={() => toggleActive(u)} className="rounded border border-slate-300 p-1.5 text-slate-600 hover:bg-slate-100" title="Toggle Active">
                    {u.is_active ? <UserX className="h-3.5 w-3.5" /> : <UserCheck className="h-3.5 w-3.5" />}
                  </button>
                  <button onClick={() => del(u)} className="rounded border border-rose-200 p-1.5 text-rose-600 hover:bg-rose-50" title="Delete">
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
