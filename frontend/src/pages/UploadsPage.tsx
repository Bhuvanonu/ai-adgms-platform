import { ChangeEvent, useEffect, useState } from "react";
import toast from "react-hot-toast";
import { Download, Trash2, Upload } from "lucide-react";
import { api, downloadBlob } from "@/services/api.ts";

export default function UploadsPage() {
  const [files, setFiles] = useState<any[]>([]);
  const load = () => { api.get("/uploads").then((r) => setFiles(r.data)); };
  useEffect(() => { load(); }, []);

  const handleUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const fd = new FormData();
    fd.append("file", f);
    fd.append("category", "general");
    try {
      await api.post("/uploads", fd, { headers: { "Content-Type": "multipart/form-data" } });
      toast.success("Uploaded!");
      load();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Upload failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Uploaded Files</h2>
          <p className="text-xs text-slate-500">All uploaded syllabi, student rosters, calendars, exam papers, and feedback scans.</p>
        </div>
        <label className="cursor-pointer inline-flex items-center gap-1.5 rounded-lg bg-[#0F2647] px-4 py-2 text-xs font-semibold text-white">
          <Upload className="h-3.5 w-3.5" /> Upload File
          <input type="file" className="hidden" onChange={handleUpload} />
        </label>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
            <tr>
              <th className="px-4 py-3">Filename</th>
              <th className="px-4 py-3">Category</th>
              <th className="px-4 py-3">Size</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {files.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-10 text-center text-slate-500">No files uploaded yet.</td></tr>
            ) : files.map((f) => (
              <tr key={f.id}>
                <td className="px-4 py-3 font-medium">{f.original_filename}</td>
                <td className="px-4 py-3 text-xs uppercase text-slate-500">{f.category}</td>
                <td className="px-4 py-3 text-xs">{(f.file_size / 1024).toFixed(1)} KB</td>
                <td className="px-4 py-3 text-xs capitalize">{f.processing_status}</td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button onClick={() => downloadBlob(`/uploads/${f.id}/download`, f.original_filename)} className="rounded border border-slate-300 p-1.5 text-slate-600 hover:bg-slate-100"><Download className="h-3.5 w-3.5" /></button>
                  <button onClick={async () => { await api.delete(`/uploads/${f.id}`); load(); }} className="rounded border border-rose-200 p-1.5 text-rose-600 hover:bg-rose-50"><Trash2 className="h-3.5 w-3.5" /></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
