import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { FilePlus2 } from "lucide-react";
import { api } from "@/services/api.ts";
import { useAuthStore } from "@/store/authStore.ts";

export default function NewCourseFilePage() {
  const { user } = useAuthStore();
  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    faculty_name: user?.full_name || "",
    academic_year: "2026-27",
    batch: "2025-27",
    term_type: "ODD",
    semester: "III Sem",
    section: "B Sec",
    subject_code: "",
    sub_code: "",
    subject_name: "",
    short_name: "",
    course_type: "PCC",
    ltp: "3:0:0",
    credits: 3,
    total_hours: 40,
    sem_start_date: "17.08.2026",
    sem_end_date: "07.12.2026",
  });

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const { data } = await api.post("/course-files", form);
      toast.success("Course File created! Now upload your syllabus & student list.");
      navigate(`/course-files/${data.id}`);
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Failed to create course file");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Create New Course File</h2>
        <p className="text-sm text-slate-500">
          Enter your course details ONCE — they will automatically populate Cover Page and ALL 19 UBDTCE template sections while preserving the original logos and formatting.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Faculty Name *</label>
            <input
              required
              value={form.faculty_name}
              onChange={(e) => setForm({ ...form, faculty_name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Academic Year *</label>
            <input
              required
              value={form.academic_year}
              onChange={(e) => setForm({ ...form, academic_year: e.target.value })}
              placeholder="2026-27"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Course Code *</label>
            <input
              required
              value={form.subject_code}
              onChange={(e) => setForm({ ...form, subject_code: e.target.value, sub_code: e.target.value })}
              placeholder="e.g. MMCB311F"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Course Title / Subject Name *</label>
            <input
              required
              value={form.subject_name}
              onChange={(e) => setForm({ ...form, subject_name: e.target.value })}
              placeholder="e.g. Web Programming using Java"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Term Type</label>
            <select
              value={form.term_type}
              onChange={(e) => setForm({ ...form, term_type: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="ODD">ODD</option>
              <option value="EVEN">EVEN</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Semester &amp; Section</label>
            <div className="grid grid-cols-2 gap-2">
              <input
                value={form.semester}
                onChange={(e) => setForm({ ...form, semester: e.target.value })}
                placeholder="III Sem"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                value={form.section}
                onChange={(e) => setForm({ ...form, section: e.target.value })}
                placeholder="A Sec"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Batch</label>
            <input
              value={form.batch}
              onChange={(e) => setForm({ ...form, batch: e.target.value })}
              placeholder="2025-27"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">L:T:P</label>
              <input
                value={form.ltp}
                onChange={(e) => setForm({ ...form, ltp: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Credits</label>
              <input
                type="number"
                value={form.credits}
                onChange={(e) => setForm({ ...form, credits: Number(e.target.value) })}
                className="w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Hours</label>
              <input
                type="number"
                value={form.total_hours}
                onChange={(e) => setForm({ ...form, total_hours: Number(e.target.value) })}
                className="w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Semester Start Date</label>
            <input
              value={form.sem_start_date}
              onChange={(e) => setForm({ ...form, sem_start_date: e.target.value })}
              placeholder="DD.MM.YYYY"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Semester End Date</label>
            <input
              value={form.sem_end_date}
              onChange={(e) => setForm({ ...form, sem_end_date: e.target.value })}
              placeholder="DD.MM.YYYY"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="flex justify-end gap-3 border-t border-slate-100 pt-4">
          <button
            type="button"
            onClick={() => navigate("/course-files")}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-lg bg-[#0F2647] px-5 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
          >
            <FilePlus2 className="h-4 w-4" />
            {saving ? "Creating..." : "Create Course File & Open Studio"}
          </button>
        </div>
      </form>
    </div>
  );
}
