import { FormEvent, useEffect, useState } from "react";
import toast from "react-hot-toast";
import { Calendar, Plus, Trash2 } from "lucide-react";
import { api } from "@/services/api.ts";

export default function AdminCalendarPage() {
  const [calendars, setCalendars] = useState<any[]>([]);
  const [hDate, setHDate] = useState("");
  const [hName, setHName] = useState("");
  const [selectedCal, setSelectedCal] = useState<number | null>(null);

  const load = () => {
    api.get("/calendar").then((r) => {
      setCalendars(r.data);
      if (r.data.length && !selectedCal) setSelectedCal(r.data[0].id);
    });
  };
  useEffect(() => { load(); }, []);

  const addHoliday = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedCal) return;
    try {
      await api.post(`/calendar/${selectedCal}/holidays`, { holiday_date: hDate, name: hName, holiday_type: "institutional" });
      toast.success("Holiday added (auto-excluded from lesson scheduling!)");
      setHDate("");
      setHName("");
      load();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Failed to add holiday");
    }
  };

  const removeHoliday = async (hid: number) => {
    await api.delete(`/calendar/holidays/${hid}`);
    toast.success("Holiday removed");
    load();
  };

  const active = calendars.find((c) => c.id === selectedCal);

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Academic Calendar &amp; Holidays</h2>
        <p className="text-xs text-slate-500">Institutional holidays configured here are automatically excluded when generating Lesson Plans.</p>
      </div>

      {active && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-[#0F2647] flex items-center gap-2"><Calendar className="h-4 w-4" /> {active.title}</h3>
              <p className="text-xs text-slate-500">{active.start_date} to {active.end_date} • Working Days: {(active.working_days || []).join(", ")}</p>
            </div>
          </div>

          <form onSubmit={addHoliday} className="flex flex-wrap gap-2">
            <input required type="date" value={hDate} onChange={(e) => setHDate(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs" />
            <input required placeholder="Holiday name" value={hName} onChange={(e) => setHName(e.target.value)} className="flex-1 min-w-48 rounded-lg border border-slate-300 px-3 py-1.5 text-xs" />
            <button type="submit" className="inline-flex items-center gap-1 rounded-lg bg-[#0F2647] px-3 py-1.5 text-xs font-semibold text-white">
              <Plus className="h-3.5 w-3.5" /> Add Holiday
            </button>
          </form>

          <div className="divide-y divide-slate-100">
            {(active.holidays || []).map((h: any) => (
              <div key={h.id} className="flex items-center justify-between py-2 text-sm">
                <div>
                  <span className="font-mono text-xs text-slate-500 mr-3">{h.holiday_date}</span>
                  <span className="font-medium text-slate-900">{h.name}</span>
                </div>
                <button onClick={() => removeHoliday(h.id)} className="text-rose-500 hover:text-rose-700"><Trash2 className="h-4 w-4" /></button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
