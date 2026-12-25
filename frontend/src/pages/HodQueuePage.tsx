import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/services/api.ts";
import { StatusBadge } from "@/components/StatusBadge.tsx";

const FILTERS = ["", "SUBMITTED", "UNDER_REVIEW", "CHANGES_REQUESTED", "APPROVED", "REJECTED"];

export default function HodQueuePage() {
  const [items, setItems] = useState<any[]>([]);
  const [filter, setFilter] = useState("");

  useEffect(() => {
    api.get(`/approvals/queue${filter ? `?status_filter=${filter}` : ""}`).then((r) => setItems(r.data));
  }, [filter]);

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-bold text-slate-900">HOD Review &amp; Approval Queue</h2>
        <p className="text-xs text-slate-500">Open any submission to inspect all 19 sections, download PDF/DOCX, add comments, request changes, approve, or reject.</p>
      </div>

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f || "ALL"}
            onClick={() => setFilter(f)}
            className={`rounded-full px-3 py-1 text-xs font-semibold border ${filter === f ? "bg-[#0F2647] text-white border-[#0F2647]" : "bg-white text-slate-700 border-slate-300"}`}
          >
            {f ? f.replace("_", " ") : "All"}
          </button>
        ))}
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
            <tr>
              <th className="px-4 py-3">Course File</th>
              <th className="px-4 py-3">Faculty</th>
              <th className="px-4 py-3">Version</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-10 text-center text-slate-500">No submissions in this queue.</td></tr>
            ) : items.map((it) => (
              <tr key={it.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-semibold text-slate-900">{it.title}</td>
                <td className="px-4 py-3 text-slate-600">{it.faculty_name}</td>
                <td className="px-4 py-3 text-xs">v{it.current_version}</td>
                <td className="px-4 py-3"><StatusBadge value={it.status} /></td>
                <td className="px-4 py-3 text-right">
                  <Link to={`/course-files/${it.id}`} className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700">
                    Review
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
