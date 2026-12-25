import { FormEvent, useEffect, useState } from "react";
import toast from "react-hot-toast";
import { Download, FileStack, Upload } from "lucide-react";
import { api, downloadBlob } from "@/services/api.ts";

export default function AdminTemplatesPage() {
  const [templates, setTemplates] = useState<any[]>([]);
  const [selected, setSelected] = useState<any | null>(null);
  const [name, setName] = useState("");
  const [code, setCode] = useState("UBDTCE_MCA_COURSE_FILE");
  const [file, setFile] = useState<File | null>(null);

  const load = () => {
    api.get("/templates").then((r) => {
      setTemplates(r.data);
      if (r.data.length && !selected) setSelected(r.data[0]);
    });
  };
  useEffect(() => { load(); }, []);

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) return toast.error("Choose a .docx or .json template file");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("name", name || "UBDTCE MCA Course File Template");
    fd.append("code", code);
    fd.append("document_type", "course_file");
    const tid = toast.loading("Uploading template & detecting placeholders...");
    try {
      const { data } = await api.post("/templates/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
      toast.success(`Uploaded v${data.current_version_number} (${data.placeholders_count} placeholders detected!)`, { id: tid });
      setFile(null);
      load();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Upload failed", { id: tid });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Master Institutional Templates</h2>
        <p className="text-xs text-slate-500">Manage versioned DOCX/JSON templates. Existing generated course files remain pinned to the exact template version used.</p>
      </div>

      <form onSubmit={handleUpload} className="grid gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:grid-cols-4 items-end">
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Template Name</label>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="UBDTCE Master Template" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Template Code</label>
          <input value={code} onChange={(e) => setCode(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">DOCX / JSON File</label>
          <input type="file" accept=".docx,.json" onChange={(e) => setFile(e.target.files?.[0] || null)} className="w-full text-xs" />
        </div>
        <button type="submit" className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-[#0F2647] py-2.5 text-xs font-semibold text-white hover:bg-blue-800">
          <Upload className="h-3.5 w-3.5" /> Upload New Version
        </button>
      </form>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="space-y-3">
          {templates.map((t) => (
            <div
              key={t.id}
              onClick={() => setSelected(t)}
              className={`cursor-pointer rounded-xl border bg-white p-4 shadow-sm transition ${selected?.id === t.id ? "border-blue-600 ring-2 ring-blue-100" : "border-slate-200"}`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-bold text-slate-900 flex items-center gap-1.5"><FileStack className="h-4 w-4 text-blue-600" /> {t.name}</p>
                  <p className="text-xs text-slate-500">{t.code} • v{t.current_version_number} • {t.placeholders_count} placeholders</p>
                </div>
                <button
                  type="button"
                  onClick={(e) => { e.stopPropagation(); downloadBlob(`/templates/${t.id}/download`, `${t.code}.docx`); }}
                  className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-50"
                >
                  <Download className="h-3 w-3" /> Original
                </button>
              </div>
            </div>
          ))}
        </div>

        {selected && (
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h3 className="text-sm font-bold text-slate-900">Detected Placeholders ({selected.placeholders_count})</h3>
            <div className="flex max-h-72 flex-wrap gap-1.5 overflow-y-auto">
              {(selected.placeholders || []).map((ph: string) => (
                <span key={ph} className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-700 border border-slate-200">
                  {ph}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
