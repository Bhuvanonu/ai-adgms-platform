import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { Download, FileArchive, FilePlus2, FolderOpen, Search, Trash2 } from "lucide-react";
import { api, downloadBlob } from "@/services/api.ts";
import { useAuthStore } from "@/store/authStore.ts";
import type { CourseFile } from "@/types/index.ts";
import { StatusBadge } from "@/components/StatusBadge.tsx";

export default function CourseFilesListPage() {
  const { user } = useAuthStore();
  const [files, setFiles] = useState<CourseFile[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api
      .get<CourseFile[]>("/course-files")
      .then((r) => setFiles(r.data))
      .catch(() => toast.error("Failed to load course files"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const filtered = files.filter((f) =>
    `${f.title} ${f.subject_code} ${f.faculty_name} ${f.academic_year}`
      .toLowerCase()
      .includes(search.toLowerCase())
  );

  const handleDownload = async (cf: CourseFile, fmt: "docx" | "pdf") => {
    const tid = toast.loading(`Generating merged ${fmt.toUpperCase()}...`);
    try {
      await downloadBlob(
        `/export/course-file/${cf.id}/merged?format=${fmt}`,
        `UBDTCE_${cf.subject_code || cf.id}_Complete.${fmt}`
      );
      toast.success(`Downloaded merged ${fmt.toUpperCase()}`, { id: tid });
    } catch {
      toast.error("Export failed", { id: tid });
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Soft-delete this course file?")) return;
    try {
      await api.delete(`/course-files/${id}`);
      toast.success("Course file deleted");
      load();
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Could not delete");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Course Files</h2>
          <p className="text-xs text-slate-500">
            Open any Course File to edit details once, generate all 19 sections separately, or download the merged DOCX/PDF.
          </p>
        </div>
        {user?.role !== "hod" && (
          <Link
            to="/course-files/new"
            className="inline-flex items-center gap-2 rounded-lg bg-[#0F2647] px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
          >
            <FilePlus2 className="h-4 w-4" />
            New Course File
          </Link>
        )}
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search by subject, code, faculty..."
          className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-blue-600 focus:outline-none"
        />
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-600">
            <tr>
              <th className="px-4 py-3">Course File</th>
              <th className="px-4 py-3">Faculty</th>
              <th className="px-4 py-3">Term</th>
              <th className="px-4 py-3">Readiness</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                  Loading course files...
                </td>
              </tr>
            ) : filtered.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                  <FolderOpen className="mx-auto mb-2 h-8 w-8 text-slate-300" />
                  No course files found.
                </td>
              </tr>
            ) : (
              filtered.map((cf) => (
                <tr key={cf.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <Link to={`/course-files/${cf.id}`} className="font-semibold text-blue-700 hover:underline">
                      {cf.title}
                    </Link>
                    <p className="text-xs text-slate-500">
                      {cf.subject_code || "—"} • v{cf.current_version} • {cf.students_count || 0} students
                    </p>
                  </td>
                  <td className="px-4 py-3 text-slate-700">{cf.faculty_name}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {cf.academic_year} • {cf.term_type} {cf.semester} {cf.section}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <div className="h-2 w-20 overflow-hidden rounded-full bg-slate-200">
                        <div
                          className="h-full bg-emerald-600"
                          style={{
                            width: `${Math.round(
                              ((cf.ready_sections_count || 0) / (cf.total_sections_count || 20)) * 100
                            )}%`,
                          }}
                        />
                      </div>
                      <span className="text-xs text-slate-600">
                        {cf.ready_sections_count || 0}/{cf.total_sections_count || 20}
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge value={cf.status} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        onClick={() => handleDownload(cf, "docx")}
                        title="Download Merged DOCX"
                        className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-blue-50"
                      >
                        <Download className="mr-1 inline h-3 w-3" />
                        DOCX
                      </button>
                      <button
                        onClick={() => handleDownload(cf, "pdf")}
                        title="Download Merged PDF"
                        className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-rose-50"
                      >
                        <FileArchive className="mr-1 inline h-3 w-3" />
                        PDF
                      </button>
                      {user?.role !== "hod" && !cf.is_locked && (
                        <button
                          onClick={() => handleDelete(cf.id)}
                          title="Delete"
                          className="rounded border border-rose-200 p-1 text-rose-600 hover:bg-rose-50"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
