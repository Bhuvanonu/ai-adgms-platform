import { ChangeEvent, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import toast from "react-hot-toast";
import {
  AlertTriangle,
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  Download,
  FileArchive,
  FileDown,
  FileText,
  Grid3X3,
  History,
  Plus,
  Save,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, downloadBlob } from "@/services/api.ts";
import { useAuthStore } from "@/store/authStore.ts";
import type { CourseFile, ValidationReport } from "@/types/index.ts";
import { StatusBadge } from "@/components/StatusBadge.tsx";
import { cn } from "@/utils/cn.ts";

type TabId = "details" | "uploads" | "schedule" | "assessment" | "copo" | "downloads" | "workflow";

const PO_COLS = ["PO1", "PO2", "PO3", "PO4", "PO5", "PO6", "PO7", "PO8", "PSO1", "PSO2"];
const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

export default function CourseFileStudioPage() {
  const { id } = useParams();
  const { user } = useAuthStore();
  const [cf, setCf] = useState<CourseFile | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [tab, setTab] = useState<TabId>("downloads");
  const [validation, setValidation] = useState<ValidationReport | null>(null);
  const [history, setHistory] = useState<{ logs: any[]; comments: any[]; versions: any[] }>({
    logs: [],
    comments: [],
    versions: [],
  });
  const [remarks, setRemarks] = useState("");
  const [capabilities, setCapabilities] = useState<{ tesseract_available: boolean; libreoffice_available: boolean; pdf_engine: string } | null>(null);
  const [weeklySlots, setWeeklySlots] = useState<Record<string, number>>({
    Tuesday: 1,
    Wednesday: 1,
    Thursday: 1,
  });

  const canEdit = user?.role !== "hod" && cf && !cf.is_locked;

  const load = async () => {
    if (!id) return;
    setLoading(true);
    try {
      const [cfRes, histRes, capRes] = await Promise.all([
        api.get<CourseFile>(`/course-files/${id}`),
        api.get(`/approvals/course-file/${id}/history`),
        api.get("/syllabus/capabilities"),
      ]);
      setCf(cfRes.data);
      setHistory(histRes.data);
      setCapabilities(capRes.data);
      const savedSlots = cfRes.data.sections_data?.lesson_plan?.weekly_slots;
      if (savedSlots) setWeeklySlots(savedSlots);
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Failed to load course file");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [id]);

  const updateSec = (key: string, value: any) => {
    if (!cf) return;
    setCf({
      ...cf,
      sections_data: { ...(cf.sections_data || {}), [key]: value },
    });
  };

  const handleSave = async () => {
    if (!cf || !canEdit) return;
    setSaving(true);
    try {
      const { data } = await api.put(`/course-files/${cf.id}`, {
        faculty_name: cf.faculty_name,
        academic_year: cf.academic_year,
        batch: cf.batch,
        term_type: cf.term_type,
        semester: cf.semester,
        section: cf.section,
        subject_code: cf.subject_code,
        sub_code: cf.sub_code,
        subject_name: cf.subject_name,
        short_name: cf.short_name,
        course_type: cf.course_type,
        ltp: cf.ltp,
        credits: cf.credits,
        total_hours: cf.total_hours,
        cie_marks_max: cf.cie_marks_max,
        see_marks_max: cf.see_marks_max,
        exam_hours: cf.exam_hours,
        sem_start_date: cf.sem_start_date,
        sem_end_date: cf.sem_end_date,
        test1_schedule: cf.test1_schedule,
        test2_schedule: cf.test2_schedule,
        sections_data: cf.sections_data,
      });
      setCf(data);
      if (data.validation) setValidation(data.validation);
      toast.success("Saved! Details applied across all 19 sections.");
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Save failed");
    } finally {
      setSaving(false);
    }
  };

  const uploadRawFile = async (file: File, category: string) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("category", category);
    const { data } = await api.post("/uploads", fd, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data.id as number;
  };

  const handleSyllabusUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !cf) return;
    const tid = toast.loading("Uploading & analyzing syllabus...");
    try {
      const fid = await uploadRawFile(file, "syllabus");
      const { data } = await api.post(`/course-files/${cf.id}/upload-syllabus?file_id=${fid}`);
      setCf({ ...data.course_file, sections_status: data.sections_status });
      const warnCount = data.extraction?.warnings?.length || 0;
      toast.success(
        warnCount
          ? `Syllabus parsed with ${warnCount} warning(s). Review extracted fields.`
          : "Syllabus extracted and applied to all templates!",
        { id: tid }
      );
      if (data.extraction?.warnings?.length) {
        data.extraction.warnings.slice(0, 2).forEach((w: string) => toast(w, { icon: "⚠️" }));
      }
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Syllabus upload failed", { id: tid });
    }
    e.target.value = "";
  };

  const handleStudentsUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !cf) return;
    const tid = toast.loading("Extracting student USN & names...");
    try {
      const fid = await uploadRawFile(file, "students");
      const { data } = await api.post(`/course-files/${cf.id}/import-students?file_id=${fid}`);
      setCf({ ...data.course_file, sections_status: data.sections_status });
      const count = data.import_result?.count || 0;
      toast.success(`Imported ${count} student(s) (${data.import_result?.method})`, { id: tid });
      if (data.import_result?.warnings?.length) {
        data.import_result.warnings.slice(0, 2).forEach((w: string) => toast(w, { icon: "⚠️" }));
      }
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Student import failed", { id: tid });
    }
    e.target.value = "";
  };

  const handleAttachmentUpload = async (e: ChangeEvent<HTMLInputElement>, key: "calendar_image" | "see_paper_image" | "feedback_image", label: string) => {
    const file = e.target.files?.[0];
    if (!file || !cf) return;
    const tid = toast.loading(`Attaching ${label}...`);
    try {
      const fid = await uploadRawFile(file, key);
      await api.post(`/course-files/${cf.id}/attach-section-file?attachment_key=${key}&file_id=${fid}`);
      toast.success(`${label} attached and will embed inside DOCX/PDF!`, { id: tid });
      load();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Attachment failed", { id: tid });
    }
    e.target.value = "";
  };

  const handleGenerateLessonPlan = async () => {
    if (!cf) return;
    const tid = toast.loading("Generating holiday-aware lesson plan...");
    try {
      const { data } = await api.post(`/course-files/${cf.id}/generate-lesson-plan`, {
        start_date: cf.sem_start_date || "2026-08-17",
        end_date: cf.sem_end_date || "2026-12-07",
        working_days: DAYS,
        weekly_slots: weeklySlots,
        calendar_id: cf.calendar_id,
      });
      toast.success(`Generated ${data.total_classes} class entries (${data.holidays_excluded} holiday(s) excluded)!`, { id: tid });
      load();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Failed to schedule lesson plan", { id: tid });
    }
  };

  const handleValidate = async () => {
    if (!cf) return;
    const { data } = await api.post<ValidationReport>(`/course-files/${cf.id}/validate`);
    setValidation(data);
    setTab("workflow");
    toast(data.can_submit ? "Validation passed — ready to submit!" : "Critical validation errors found.", {
      icon: data.can_submit ? "✅" : "⚠️",
    });
  };

  const handleSubmitForApproval = async () => {
    if (!cf) return;
    try {
      await handleSave();
      await api.post(`/approvals/course-file/${cf.id}/submit`, { remarks });
      toast.success("Course File submitted for HOD review!");
      setRemarks("");
      load();
    } catch (err: any) {
      const val = err?.response?.data?.detail?.validation;
      if (val) {
        setValidation(val);
        setTab("workflow");
        toast.error("Fix critical validation errors before submitting.");
      } else {
        toast.error(err?.response?.data?.detail || "Submission failed");
      }
    }
  };

  const handleHodAction = async (action: "start_review" | "request_changes" | "approve" | "reject") => {
    if (!cf) return;
    try {
      await api.post(`/approvals/course-file/${cf.id}/transition/${action}`, { remarks });
      toast.success(`Action completed: ${action.replace("_", " ").toUpperCase()}`);
      setRemarks("");
      load();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Action failed");
    }
  };

  const handleNewRevision = async () => {
    if (!cf) return;
    try {
      await api.post(`/approvals/course-file/${cf.id}/new-revision`, { remarks: remarks || "New faculty revision" });
      toast.success("Created new editable revision!");
      load();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Failed to create revision");
    }
  };

  const dlSection = async (sectionNo: number, fmt: "docx" | "pdf") => {
    if (!cf) return;
    const tid = toast.loading(`Generating Section ${sectionNo} (${fmt.toUpperCase()})...`);
    try {
      await downloadBlob(`/export/course-file/${cf.id}/section/${sectionNo}?format=${fmt}`, `section_${sectionNo}.${fmt}`);
      toast.success(`Downloaded Section ${sectionNo} (${fmt.toUpperCase()})`, { id: tid });
    } catch {
      toast.error("Download failed", { id: tid });
    }
  };

  const dlMerged = async (fmt: "docx" | "pdf") => {
    if (!cf) return;
    const tid = toast.loading(`Building complete merged Course File (${fmt.toUpperCase()})...`);
    try {
      await downloadBlob(`/export/course-file/${cf.id}/merged?format=${fmt}`, `UBDTCE_Complete_Course_File.${fmt}`);
      toast.success(`Downloaded merged Course File (${fmt.toUpperCase()})`, { id: tid });
    } catch {
      toast.error("Merged export failed", { id: tid });
    }
  };

  const dlZip = async (fmt: "docx" | "pdf" | "both") => {
    if (!cf) return;
    const tid = toast.loading("Bundling all 20 separate section files into ZIP...");
    try {
      await downloadBlob(`/export/course-file/${cf.id}/zip?format=${fmt}`, `UBDTCE_All_Sections_${fmt}.zip`);
      toast.success("Downloaded all sections ZIP!", { id: tid });
    } catch {
      toast.error("ZIP export failed", { id: tid });
    }
  };

  if (loading || !cf) {
    return <div className="py-16 text-center text-sm text-slate-500">Loading Course File Studio...</div>;
  }

  const secData = cf.sections_data || {};
  const syllabus = secData.syllabus || { objectives: [], modules: [], textbooks: [], web_links: [], course_outcomes: [] };
  const students: Array<{ usn: string; name: string }> = secData.students || [];
  const lpEntries: any[] = secData.lesson_plan?.entries || [];
  const cieMarks: Record<string, any> = Array.isArray(secData.cie_marks)
    ? Object.fromEntries(secData.cie_marks.map((r: any) => [r.usn, r]))
    : secData.cie_marks || {};
  const attendance = secData.attendance || { total_conducted: 0, records: {} };
  const ra = secData.result_analysis || { appeared: 0, passed: 0, fcd: 0, fc: 0, sc: 0, pass_class: 0, fail: 0 };
  const copo = secData.copo || { matrix: {}, justifications: [], course_outcomes: [] };
  const attachments = secData.attachments || {};
  const cocurricular = secData.cocurricular || { activities: [], gaps: [] };

  const raChartData = [
    { name: "FCD", count: Number(ra.fcd || 0) },
    { name: "FC", count: Number(ra.fc || 0) },
    { name: "SC", count: Number(ra.sc || 0) },
    { name: "Pass", count: Number(ra.pass_class || 0) },
    { name: "Fail", count: Number(ra.fail || 0) },
  ];

  const getPoAvg = (col: string) => {
    const mat = copo.matrix || {};
    const vals: number[] = [];
    for (let i = 1; i <= 5; i++) {
      const v = Number(mat[`CO${i}`]?.[col]);
      if (v >= 1 && v <= 3) vals.push(v);
    }
    return vals.length ? (vals.reduce((a, b) => a + b, 0) / vals.length).toFixed(2) : "-";
  };

  const tabs: Array<{ id: TabId; label: string; icon: any }> = [
    { id: "downloads", label: "All 19 Sections & Downloads", icon: FileDown },
    { id: "details", label: "Master Details (Once)", icon: FileText },
    { id: "uploads", label: "Syllabus, Students & Scans", icon: Upload },
    { id: "schedule", label: "Lesson Plan & Timetable", icon: CalendarDays },
    { id: "assessment", label: "CIE, Marks, Att. & Results", icon: ClipboardCheck },
    { id: "copo", label: "CO-PO & Co-curricular", icon: Grid3X3 },
    { id: "workflow", label: "Validate & Approvals", icon: ShieldCheck },
  ];

  return (
    <div className="space-y-5">
      {/* Sticky Action Header */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-xl font-bold text-[#0F2647]">{cf.title}</h2>
              <StatusBadge value={cf.status} />
              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                v{cf.current_version}
              </span>
              {cf.is_locked && (
                <span className="rounded bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800">
                  Locked (Approved)
                </span>
              )}
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {cf.faculty_name} • {cf.academic_year} ({cf.term_type}) • {cf.semester} {cf.section} • Original UBDTCE Logos &amp; Formatting Preserved
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {canEdit && (
              <button
                onClick={handleSave}
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
              >
                <Save className="h-3.5 w-3.5" />
                {saving ? "Saving..." : "Save All"}
              </button>
            )}
            <button
              onClick={() => dlMerged("docx")}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#0F2647] px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <Download className="h-3.5 w-3.5" />
              Merged DOCX
            </button>
            <button
              onClick={() => dlMerged("pdf")}
              className="inline-flex items-center gap-1.5 rounded-lg bg-rose-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-rose-800"
            >
              <Download className="h-3.5 w-3.5" />
              Merged PDF
            </button>
            <button
              onClick={handleValidate}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
              Validate
            </button>
          </div>
        </div>

        {/* Tabs */}
        <div className="mt-4 flex gap-1 overflow-x-auto border-t border-slate-100 pt-3">
          {tabs.map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={cn(
                  "inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-2 text-xs font-semibold transition",
                  tab === t.id
                    ? "bg-[#0F2647] text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                )}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* TAB: DOWNLOADS (ALL 19 SEPARATE + MERGED) */}
      {tab === "downloads" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-blue-200 bg-blue-50/70 p-4">
            <div>
              <p className="text-sm font-bold text-[#0F2647]">
                Generate Separate Documents OR One Complete Merged Course File
              </p>
              <p className="text-xs text-slate-600">
                Every file keeps the exact original UBDTCE &amp; VTU logos, borders, tables, fonts, and signature blocks.
                {capabilities && (
                  <span className="ml-1 font-medium">
                    (PDF engine: {capabilities.libreoffice_available ? "LibreOffice Headless" : "UBDTCE ReportLab Mirror"})
                  </span>
                )}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => dlZip("docx")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-blue-300 bg-white px-3 py-2 text-xs font-semibold text-blue-800 hover:bg-blue-100"
              >
                <FileArchive className="h-3.5 w-3.5" />
                ZIP (All DOCX)
              </button>
              <button
                onClick={() => dlZip("both")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-blue-300 bg-white px-3 py-2 text-xs font-semibold text-blue-800 hover:bg-blue-100"
              >
                <FileArchive className="h-3.5 w-3.5" />
                ZIP (DOCX + PDF)
              </button>
            </div>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-600">
                <tr>
                  <th className="px-4 py-3 w-16">Sl.No</th>
                  <th className="px-4 py-3">Course File Section (Exact Institutional Order)</th>
                  <th className="px-4 py-3 w-36">Status</th>
                  <th className="px-4 py-3 w-48 text-right">Individual Download</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(cf.sections_status || []).map((s) => (
                  <tr key={s.section_no} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-bold text-slate-700">
                      {s.section_no === 0 ? "Cover" : `${s.section_no}.`}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{s.title}</p>
                      <p className="text-xs text-slate-500">{s.description}</p>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={s.readiness} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex gap-1.5">
                        <button
                          onClick={() => dlSection(s.section_no, "docx")}
                          className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-blue-50 hover:text-blue-700"
                        >
                          DOCX
                        </button>
                        <button
                          onClick={() => dlSection(s.section_no, "pdf")}
                          className="rounded-md border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                        >
                          PDF
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB: MASTER DETAILS (ENTER ONCE) */}
      {tab === "details" && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <h3 className="text-base font-bold text-slate-900">
            Master Course Details — Enter Once, Applied to ALL 19 Templates
          </h3>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              ["faculty_name", "Faculty Name"],
              ["academic_year", "Academic Year (e.g. 2026-27)"],
              ["batch", "Batch (e.g. 2025-27)"],
              ["term_type", "Term Type (ODD / EVEN)"],
              ["semester", "Semester (e.g. III Sem)"],
              ["section", "Section (e.g. B Sec)"],
              ["subject_code", "Course Code"],
              ["sub_code", "Sub Code (Cover Row)"],
              ["subject_name", "Course Title / Subject Name"],
              ["short_name", "Short Name (e.g. WPJ)"],
              ["course_type", "Course Type (PCC/PEC/OEC)"],
              ["ltp", "Teaching Hours L:T:P"],
              ["sem_start_date", "Sem Start Date (DD.MM.YYYY)"],
              ["sem_end_date", "Sem End Date (DD.MM.YYYY)"],
              ["test1_schedule", "Test-1 Tentative Schedule"],
              ["test2_schedule", "Test-2 Tentative Schedule"],
            ].map(([field, label]) => (
              <div key={field}>
                <label className="mb-1 block text-xs font-semibold text-slate-700">{label}</label>
                <input
                  disabled={!canEdit}
                  value={(cf as any)[field] || ""}
                  onChange={(e) => setCf({ ...cf, [field]: e.target.value })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
                />
              </div>
            ))}
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Credits</label>
              <input
                type="number"
                disabled={!canEdit}
                value={cf.credits}
                onChange={(e) => setCf({ ...cf, credits: Number(e.target.value) })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Total Pedagogy Hours</label>
              <input
                type="number"
                disabled={!canEdit}
                value={cf.total_hours}
                onChange={(e) => setCf({ ...cf, total_hours: Number(e.target.value) })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
              />
            </div>
          </div>
          {canEdit && (
            <div className="flex justify-end pt-2">
              <button
                onClick={handleSave}
                className="inline-flex items-center gap-2 rounded-lg bg-[#0F2647] px-5 py-2 text-sm font-semibold text-white hover:bg-blue-800"
              >
                <Save className="h-4 w-4" />
                Save &amp; Sync to All Templates
              </button>
            </div>
          )}
        </div>
      )}

      {/* TAB: UPLOADS (SYLLABUS, STUDENTS IMAGE/EXCEL, SCANS) */}
      {tab === "uploads" && (
        <div className="space-y-6">
          {capabilities && !capabilities.tesseract_available && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <strong>Tesseract OCR binary not detected on this host:</strong> Digital PDF, DOCX, Excel, and CSV extraction works fully right now. For automatic OCR of scanned syllabus/student-list images, install Tesseract-OCR (instructions in README) or review/edit rows manually below.
              </div>
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-2">
            {/* Syllabus Upload */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-bold text-slate-900">1. Upload Syllabus Copy (PDF / DOCX / Image)</h3>
              <p className="mt-1 text-xs text-slate-500">
                Auto-extracts Subject Code, Title, Credits, Hours, Objectives, Modules 1–5, Textbooks, Links, and COs.
              </p>
              <label className="mt-3 flex cursor-pointer items-center justify-center gap-2 rounded-lg border-2 border-dashed border-blue-300 bg-blue-50/50 py-5 text-xs font-semibold text-blue-700 hover:bg-blue-50">
                <Upload className="h-4 w-4" />
                Choose Syllabus File
                <input type="file" accept=".pdf,.docx,.png,.jpg,.jpeg" className="hidden" onChange={handleSyllabusUpload} disabled={!canEdit} />
              </label>
              <p className="mt-2 text-xs text-slate-600">
                Detected: <strong>{(syllabus.modules || []).length}</strong> module(s),{" "}
                <strong>{(syllabus.course_outcomes || []).length}</strong> CO(s),{" "}
                <strong>{(syllabus.textbooks || []).length}</strong> textbook(s).
              </p>
            </div>

            {/* Students Upload */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-bold text-slate-900">2. Upload Students List (Excel / CSV / PDF / Image)</h3>
              <p className="mt-1 text-xs text-slate-500">
                Populates Sections 8 (Students List), 10 (CIE Marks), 11 (Weak/Bright), and 15 (Attendance) automatically!
              </p>
              <label className="mt-3 flex cursor-pointer items-center justify-center gap-2 rounded-lg border-2 border-dashed border-emerald-300 bg-emerald-50/50 py-5 text-xs font-semibold text-emerald-700 hover:bg-emerald-50">
                <Upload className="h-4 w-4" />
                Choose Student Roster File / Image
                <input type="file" accept=".xlsx,.xls,.csv,.pdf,.docx,.png,.jpg,.jpeg" className="hidden" onChange={handleStudentsUpload} disabled={!canEdit} />
              </label>
              <p className="mt-2 text-xs text-slate-600">
                Currently loaded: <strong>{students.length}</strong> student(s).
              </p>
            </div>
          </div>

          {/* Institutional Scans for Sections 3, 14, 18 */}
          <div className="grid gap-4 md:grid-cols-3">
            {[
              { key: "calendar_image" as const, title: "Sec 3: Calendar of Events Scan", desc: "PNG/JPG/PDF embedded directly inside Sec 3" },
              { key: "see_paper_image" as const, title: "Sec 14: University SEE Paper", desc: "PNG/JPG/PDF embedded directly inside Sec 14" },
              { key: "feedback_image" as const, title: "Sec 18: Appraisal / Feedback", desc: "PNG/JPG/PDF embedded directly inside Sec 18" },
            ].map((item) => (
              <div key={item.key} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <h4 className="text-xs font-bold text-slate-900">{item.title}</h4>
                <p className="mt-0.5 text-[11px] text-slate-500">{item.desc}</p>
                {attachments[`${item.key}_name`] && (
                  <p className="mt-2 truncate rounded bg-emerald-50 px-2 py-1 text-[11px] font-medium text-emerald-700">
                    Attached: {attachments[`${item.key}_name`]}
                  </p>
                )}
                <label className="mt-3 block cursor-pointer rounded-lg border border-slate-300 bg-slate-50 py-2 text-center text-xs font-semibold text-slate-700 hover:bg-slate-100">
                  Upload Image / PDF
                  <input type="file" accept=".pdf,.png,.jpg,.jpeg" className="hidden" onChange={(e) => handleAttachmentUpload(e, item.key, item.title)} disabled={!canEdit} />
                </label>
              </div>
            ))}
          </div>

          {/* Extracted Syllabus Editor */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">Review &amp; Edit Extracted Syllabus (Modules 1–5 &amp; COs)</h3>
              {canEdit && (
                <button
                  onClick={() => {
                    const mods = [...(syllabus.modules || [])];
                    mods.push({ module_number: mods.length + 1, module_name: `Module ${mods.length + 1}`, raw_content: "", topics: [] });
                    updateSec("syllabus", { ...syllabus, modules: mods });
                  }}
                  className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-50"
                >
                  <Plus className="h-3 w-3" /> Add Module
                </button>
              )}
            </div>
            {(syllabus.modules || []).map((m: any, idx: number) => (
              <div key={idx} className="grid gap-2 rounded-lg border border-slate-200 bg-slate-50/50 p-3 sm:grid-cols-4">
                <input
                  disabled={!canEdit}
                  value={m.module_name || ""}
                  onChange={(e) => {
                    const next = [...syllabus.modules];
                    next[idx] = { ...m, module_name: e.target.value };
                    updateSec("syllabus", { ...syllabus, modules: next });
                  }}
                  placeholder={`Module ${m.module_number} Name`}
                  className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold"
                />
                <textarea
                  disabled={!canEdit}
                  rows={2}
                  value={m.raw_content || ""}
                  onChange={(e) => {
                    const next = [...syllabus.modules];
                    next[idx] = { ...m, raw_content: e.target.value };
                    updateSec("syllabus", { ...syllabus, modules: next });
                  }}
                  placeholder="Syllabus topics (separate by semicolons for auto lesson scheduling)"
                  className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs sm:col-span-3"
                />
              </div>
            ))}

            <div className="border-t border-slate-100 pt-3">
              <div className="mb-2 flex items-center justify-between">
                <h4 className="text-xs font-bold text-slate-800">Course Outcomes (CO1–CO5)</h4>
                {canEdit && (
                  <button
                    onClick={() => {
                      const cos = [...(syllabus.course_outcomes || [])];
                      cos.push({ code: `CO${cos.length + 1}`, description: "", blooms_level: "L2" });
                      updateSec("syllabus", { ...syllabus, course_outcomes: cos });
                    }}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs font-semibold hover:bg-slate-50"
                  >
                    <Plus className="h-3 w-3" /> Add CO
                  </button>
                )}
              </div>
              <div className="space-y-2">
                {(syllabus.course_outcomes || []).map((co: any, idx: number) => (
                  <div key={idx} className="flex gap-2">
                    <input
                      disabled={!canEdit}
                      value={co.code}
                      onChange={(e) => {
                        const next = [...syllabus.course_outcomes];
                        next[idx] = { ...co, code: e.target.value };
                        updateSec("syllabus", { ...syllabus, course_outcomes: next });
                      }}
                      className="w-20 rounded border border-slate-300 px-2 py-1.5 text-xs font-bold"
                    />
                    <input
                      disabled={!canEdit}
                      value={co.description}
                      onChange={(e) => {
                        const next = [...syllabus.course_outcomes];
                        next[idx] = { ...co, description: e.target.value };
                        updateSec("syllabus", { ...syllabus, course_outcomes: next });
                      }}
                      placeholder="Course Outcome statement"
                      className="flex-1 rounded border border-slate-300 px-2 py-1.5 text-xs"
                    />
                    <input
                      disabled={!canEdit}
                      value={co.blooms_level}
                      onChange={(e) => {
                        const next = [...syllabus.course_outcomes];
                        next[idx] = { ...co, blooms_level: e.target.value };
                        updateSec("syllabus", { ...syllabus, course_outcomes: next });
                      }}
                      placeholder="L1-L6"
                      className="w-16 rounded border border-slate-300 px-2 py-1.5 text-xs text-center"
                    />
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Student List Editor */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">Students Roster ({students.length})</h3>
              {canEdit && (
                <button
                  onClick={() => updateSec("students", [...students, { usn: "", name: "" }])}
                  className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-50"
                >
                  <Plus className="h-3 w-3" /> Add Student
                </button>
              )}
            </div>
            <div className="max-h-72 overflow-y-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50 sticky top-0">
                  <tr>
                    <th className="px-3 py-2 text-left w-12">#</th>
                    <th className="px-3 py-2 text-left w-44">USN</th>
                    <th className="px-3 py-2 text-left">Student Name</th>
                    <th className="px-3 py-2 w-12"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {students.map((st, idx) => (
                    <tr key={idx}>
                      <td className="px-3 py-1.5 text-slate-500">{idx + 1}</td>
                      <td className="px-3 py-1.5">
                        <input
                          disabled={!canEdit}
                          value={st.usn}
                          onChange={(e) => {
                            const next = [...students];
                            next[idx] = { ...st, usn: e.target.value.toUpperCase() };
                            updateSec("students", next);
                          }}
                          className="w-full rounded border border-slate-200 px-2 py-1"
                        />
                      </td>
                      <td className="px-3 py-1.5">
                        <input
                          disabled={!canEdit}
                          value={st.name}
                          onChange={(e) => {
                            const next = [...students];
                            next[idx] = { ...st, name: e.target.value };
                            updateSec("students", next);
                          }}
                          className="w-full rounded border border-slate-200 px-2 py-1"
                        />
                      </td>
                      <td className="px-3 py-1.5 text-right">
                        {canEdit && (
                          <button
                            onClick={() => updateSec("students", students.filter((_, i) => i !== idx))}
                            className="text-rose-500 hover:text-rose-700"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB: LESSON PLAN & TIMETABLE */}
      {tab === "schedule" && (
        <div className="space-y-5">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold text-slate-900">Automated Holiday-Aware Lesson Plan Generator</h3>
                <p className="text-xs text-slate-500">Configure weekly lecture slots per day, then click Generate to map syllabus topics chronologically.</p>
              </div>
              {canEdit && (
                <button
                  onClick={handleGenerateLessonPlan}
                  className="inline-flex items-center gap-2 rounded-lg bg-[#0F2647] px-4 py-2 text-xs font-semibold text-white hover:bg-blue-800"
                >
                  <Sparkles className="h-4 w-4" />
                  Auto-Generate Lesson Plan
                </button>
              )}
            </div>
            <div className="grid grid-cols-3 gap-3 sm:grid-cols-6">
              {DAYS.map((d) => (
                <div key={d} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-center">
                  <p className="text-xs font-semibold text-slate-700">{d.slice(0, 3)}</p>
                  <input
                    type="number"
                    min={0}
                    max={4}
                    disabled={!canEdit}
                    value={weeklySlots[d] || 0}
                    onChange={(e) => setWeeklySlots({ ...weeklySlots, [d]: Number(e.target.value) })}
                    className="mt-1 w-14 rounded border border-slate-300 bg-white px-2 py-1 text-center text-xs"
                  />
                  <p className="mt-0.5 text-[10px] text-slate-500">hrs/wk</p>
                </div>
              ))}
            </div>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-2 py-2.5">Sl</th>
                  <th className="px-2 py-2.5">Week</th>
                  <th className="px-2 py-2.5">Plan Date</th>
                  <th className="px-2 py-2.5">Mod</th>
                  <th className="px-2 py-2.5 text-left">Topic Covered</th>
                  <th className="px-2 py-2.5 text-left">Methodology</th>
                  <th className="px-2 py-2.5">Exec Date</th>
                  <th className="px-2 py-2.5">CO</th>
                  <th className="px-2 py-2.5">RBT</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {lpEntries.map((row, idx) => (
                  <tr key={idx}>
                    <td className="px-2 py-1.5 text-center">{idx + 1}</td>
                    <td className="px-2 py-1.5 text-center w-20">{row.week_no}</td>
                    <td className="px-2 py-1.5 w-24">
                      <input
                        disabled={!canEdit}
                        value={row.planned_date || ""}
                        onChange={(e) => {
                          const next = [...lpEntries];
                          next[idx] = { ...row, planned_date: e.target.value };
                          updateSec("lesson_plan", { ...(secData.lesson_plan || {}), entries: next });
                        }}
                        className="w-full rounded border border-slate-200 px-1.5 py-1 text-center"
                      />
                    </td>
                    <td className="px-2 py-1.5 text-center w-12">{row.module_no}</td>
                    <td className="px-2 py-1.5">
                      <input
                        disabled={!canEdit}
                        value={row.topic || ""}
                        onChange={(e) => {
                          const next = [...lpEntries];
                          next[idx] = { ...row, topic: e.target.value };
                          updateSec("lesson_plan", { ...(secData.lesson_plan || {}), entries: next });
                        }}
                        className="w-full rounded border border-slate-200 px-1.5 py-1"
                      />
                    </td>
                    <td className="px-2 py-1.5 w-36">
                      <input
                        disabled={!canEdit}
                        value={row.methodology || ""}
                        onChange={(e) => {
                          const next = [...lpEntries];
                          next[idx] = { ...row, methodology: e.target.value };
                          updateSec("lesson_plan", { ...(secData.lesson_plan || {}), entries: next });
                        }}
                        className="w-full rounded border border-slate-200 px-1.5 py-1"
                      />
                    </td>
                    <td className="px-2 py-1.5 w-24">
                      <input
                        disabled={!canEdit}
                        value={row.execution_date || ""}
                        onChange={(e) => {
                          const next = [...lpEntries];
                          next[idx] = { ...row, execution_date: e.target.value };
                          updateSec("lesson_plan", { ...(secData.lesson_plan || {}), entries: next });
                        }}
                        className="w-full rounded border border-slate-200 px-1.5 py-1 text-center"
                      />
                    </td>
                    <td className="px-2 py-1.5 w-14 text-center">{row.co}</td>
                    <td className="px-2 py-1.5 w-14 text-center">{row.rbt_level}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB: CIE MARKS, ATTENDANCE & RESULT ANALYSIS */}
      {tab === "assessment" && (
        <div className="space-y-6">
          {/* CIE Marks + Attendance */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-bold text-slate-900">CIE Marks (Sec 10 &amp; 11) &amp; Attendance (Sec 15)</h3>
              <div className="flex items-center gap-2 text-xs">
                <span className="font-semibold text-slate-600">Total Classes Conducted:</span>
                <input
                  type="number"
                  disabled={!canEdit}
                  value={attendance.total_conducted || 0}
                  onChange={(e) => updateSec("attendance", { ...attendance, total_conducted: Number(e.target.value) })}
                  className="w-20 rounded border border-slate-300 px-2 py-1 text-center"
                />
              </div>
            </div>
            {students.length === 0 ? (
              <p className="text-xs text-slate-500">Import students in the "Syllabus, Students &amp; Scans" tab first.</p>
            ) : (
              <div className="max-h-96 overflow-auto">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50 sticky top-0">
                    <tr>
                      <th className="px-2 py-2 text-left">USN</th>
                      <th className="px-2 py-2 text-left">Student Name</th>
                      <th className="px-2 py-2">IA-1 (/25)</th>
                      <th className="px-2 py-2">IA-2 (/25)</th>
                      <th className="px-2 py-2">Assign (/10)</th>
                      <th className="px-2 py-2">Proj (/15)</th>
                      <th className="px-2 py-2">Total CIA</th>
                      <th className="px-2 py-2">Attended</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {students.map((st) => {
                      const m = cieMarks[st.usn] || {};
                      const iaVals = [m.ia1, m.ia2].filter((x) => x !== undefined && x !== "").map(Number);
                      const iaAvg = iaVals.length ? iaVals.reduce((a, b) => a + b, 0) / iaVals.length : 0;
                      const tot = Math.round((iaAvg + Number(m.assignment || 0) + Number(m.project_work || 0)) * 10) / 10;
                      return (
                        <tr key={st.usn}>
                          <td className="px-2 py-1.5 font-mono">{st.usn}</td>
                          <td className="px-2 py-1.5">{st.name}</td>
                          {(["ia1", "ia2", "assignment", "project_work"] as const).map((k) => (
                            <td key={k} className="px-2 py-1.5 text-center">
                              <input
                                type="number"
                                disabled={!canEdit}
                                value={m[k] ?? ""}
                                onChange={(e) => {
                                  const next = { ...cieMarks, [st.usn]: { ...m, usn: st.usn, [k]: e.target.value } };
                                  updateSec("cie_marks", next);
                                }}
                                className="w-16 rounded border border-slate-200 px-1 py-1 text-center"
                              />
                            </td>
                          ))}
                          <td className={cn("px-2 py-1.5 text-center font-bold", tot >= 48 ? "text-emerald-700" : tot > 0 && tot < 20 ? "text-rose-700" : "")}>
                            {tot || "-"}
                          </td>
                          <td className="px-2 py-1.5 text-center">
                            <input
                              type="number"
                              disabled={!canEdit}
                              value={attendance.records?.[st.usn] ?? ""}
                              onChange={(e) => {
                                updateSec("attendance", {
                                  ...attendance,
                                  records: { ...(attendance.records || {}), [st.usn]: e.target.value },
                                });
                              }}
                              className="w-16 rounded border border-slate-200 px-1 py-1 text-center"
                            />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Result Analysis */}
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
              <h3 className="text-sm font-bold text-slate-900">Result Analysis Summary (Section 16)</h3>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  ["appeared", "Appeared"],
                  ["passed", "Passed"],
                  ["fcd", "FCD"],
                  ["fc", "FC"],
                  ["sc", "SC"],
                  ["pass_class", "Pass Class"],
                  ["fail", "Fail"],
                ].map(([k, lbl]) => (
                  <div key={k}>
                    <label className="mb-1 block text-xs font-semibold text-slate-600">{lbl}</label>
                    <input
                      type="number"
                      disabled={!canEdit}
                      value={ra[k] ?? 0}
                      onChange={(e) => updateSec("result_analysis", { ...ra, [k]: Number(e.target.value) })}
                      className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                    />
                  </div>
                ))}
              </div>
              <p className="text-xs text-slate-600">
                Pass Percentage:{" "}
                <strong>{ra.appeared > 0 ? ((ra.passed / ra.appeared) * 100).toFixed(1) : "0.0"}%</strong>
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-2 text-sm font-bold text-slate-900">Live Result Analysis Chart</h3>
              <div className="h-48 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={raChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#3b6ea5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB: CO-PO / PSO & CO-CURRICULAR */}
      {tab === "copo" && (
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h3 className="text-sm font-bold text-slate-900">CO-PO &amp; CO-PSO Correlation Matrix (Section 17)</h3>
            <p className="text-xs text-slate-500">Enter correlation levels 1 (Low), 2 (Medium), 3 (High), or leave blank. Column averages calculate automatically.</p>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-2 py-2 text-left">CO</th>
                    {PO_COLS.map((p) => (
                      <th key={p} className="px-2 py-2 text-center">{p}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {[1, 2, 3, 4, 5].map((i) => {
                    const ck = `CO${i}`;
                    return (
                      <tr key={ck}>
                        <td className="px-2 py-1.5 font-bold">{ck}</td>
                        {PO_COLS.map((p) => (
                          <td key={p} className="px-1 py-1 text-center">
                            <input
                              disabled={!canEdit}
                              value={copo.matrix?.[ck]?.[p] ?? ""}
                              onChange={(e) => {
                                const val = e.target.value.replace(/[^123]/g, "").slice(0, 1);
                                const nextMat = {
                                  ...(copo.matrix || {}),
                                  [ck]: { ...(copo.matrix?.[ck] || {}), [p]: val },
                                };
                                updateSec("copo", { ...copo, matrix: nextMat });
                              }}
                              className="w-10 rounded border border-slate-200 py-1 text-center"
                            />
                          </td>
                        ))}
                      </tr>
                    );
                  })}
                  <tr className="bg-slate-100 font-bold">
                    <td className="px-2 py-2">AVG</td>
                    {PO_COLS.map((p) => (
                      <td key={p} className="px-2 py-2 text-center text-[#0F2647]">{getPoAvg(p)}</td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">Co-curricular Activities (Section 13)</h3>
              {canEdit && (
                <button
                  onClick={() => updateSec("cocurricular", { ...cocurricular, activities: [...(cocurricular.activities || []), { activity: "", description: "", cos: "", pos: "" }] })}
                  className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-50"
                >
                  <Plus className="h-3 w-3" /> Add Activity
                </button>
              )}
            </div>
            {(cocurricular.activities || []).map((a: any, idx: number) => (
              <div key={idx} className="grid gap-2 sm:grid-cols-4">
                <input disabled={!canEdit} placeholder="Activity title" value={a.activity} onChange={(e) => { const n = [...cocurricular.activities]; n[idx] = { ...a, activity: e.target.value }; updateSec("cocurricular", { ...cocurricular, activities: n }); }} className="rounded border border-slate-300 px-2 py-1.5 text-xs" />
                <input disabled={!canEdit} placeholder="Description" value={a.description} onChange={(e) => { const n = [...cocurricular.activities]; n[idx] = { ...a, description: e.target.value }; updateSec("cocurricular", { ...cocurricular, activities: n }); }} className="rounded border border-slate-300 px-2 py-1.5 text-xs sm:col-span-2" />
                <input disabled={!canEdit} placeholder="COs / POs" value={a.cos} onChange={(e) => { const n = [...cocurricular.activities]; n[idx] = { ...a, cos: e.target.value }; updateSec("cocurricular", { ...cocurricular, activities: n }); }} className="rounded border border-slate-300 px-2 py-1.5 text-xs" />
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB: VALIDATION, APPROVAL WORKFLOW & VERSION HISTORY */}
      {tab === "workflow" && (
        <div className="space-y-5">
          {validation && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-slate-900">Validation Report</h3>
                <StatusBadge value={validation.status} />
              </div>
              {validation.critical_errors.length > 0 && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 space-y-1">
                  <p className="font-bold">Critical Errors ({validation.critical_errors.length}) — Must fix before submitting:</p>
                  {validation.critical_errors.map((e, i) => (
                    <p key={i}>• [{e.section}] {e.message}</p>
                  ))}
                </div>
              )}
              {validation.warnings.length > 0 && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 space-y-1">
                  <p className="font-bold">Warnings ({validation.warnings.length}):</p>
                  {validation.warnings.map((w, i) => (
                    <p key={i}>• [{w.section}] {w.message}</p>
                  ))}
                </div>
              )}
              {validation.suggestions.length > 0 && (
                <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-800 space-y-1">
                  <p className="font-bold">Suggestions ({validation.suggestions.length}):</p>
                  {validation.suggestions.map((s, i) => (
                    <p key={i}>• [{s.section}] {s.message}</p>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h3 className="text-sm font-bold text-slate-900">HOD Approval Actions</h3>
            <textarea
              rows={2}
              value={remarks}
              onChange={(e) => setRemarks(e.target.value)}
              placeholder="Enter submission note, review comment, change request, or rejection reason..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="flex flex-wrap gap-2">
              {user?.role !== "hod" && (cf.status === "DRAFT" || cf.status === "CHANGES_REQUESTED") && (
                <button
                  onClick={handleSubmitForApproval}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#0F2647] px-4 py-2 text-xs font-semibold text-white hover:bg-blue-800"
                >
                  <Send className="h-3.5 w-3.5" /> Submit for HOD Approval
                </button>
              )}
              {user?.role !== "hod" && cf.is_locked && (
                <button
                  onClick={handleNewRevision}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-blue-300 bg-blue-50 px-4 py-2 text-xs font-semibold text-blue-800"
                >
                  <History className="h-3.5 w-3.5" /> Create New Revision (v{cf.current_version + 1})
                </button>
              )}
              {(user?.role === "hod" || user?.role === "admin") && (
                <>
                  <button onClick={() => handleHodAction("start_review")} className="rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-2 text-xs font-semibold text-amber-800">Start Review</button>
                  <button onClick={() => handleHodAction("request_changes")} className="rounded-lg border border-orange-300 bg-orange-50 px-3.5 py-2 text-xs font-semibold text-orange-800">Request Changes</button>
                  <button onClick={() => handleHodAction("approve")} className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700">Approve &amp; Lock</button>
                  <button onClick={() => handleHodAction("reject")} className="rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-700">Reject</button>
                </>
              )}
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 text-sm font-bold text-slate-900">Approval Audit Trail</h3>
              {history.logs.length === 0 ? (
                <p className="text-xs text-slate-500">No workflow transitions yet.</p>
              ) : (
                <div className="space-y-2">
                  {history.logs.map((l) => (
                    <div key={l.id} className="rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs">
                      <p className="font-semibold text-slate-800">
                        {l.action} ({l.from_status} → {l.to_status}) • v{l.version_number}
                      </p>
                      <p className="text-slate-600">{l.actor_name}</p>
                      {l.remarks && <p className="mt-1 italic text-slate-700">"{l.remarks}"</p>}
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 text-sm font-bold text-slate-900">Version Snapshots</h3>
              <div className="space-y-2">
                {history.versions.map((v) => (
                  <div key={v.id} className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs">
                    <div>
                      <p className="font-bold text-slate-800">Version {v.version_number}</p>
                      <p className="text-slate-500">{v.change_summary} — {v.editor_name}</p>
                    </div>
                    <StatusBadge value={v.status_at_version} />
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
