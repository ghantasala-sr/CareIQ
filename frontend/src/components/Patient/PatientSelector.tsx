import { ChevronDown, Search, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { fetchPatients } from "../../api/client";
import type { Patient } from "../../types";

interface PatientSelectorProps {
  value: string;
  onChange: (patientId: string) => void;
}

const humanize = (text: string) => text.replaceAll("_", " ");

const RISK_TONE: Record<string, string> = {
  critical: "bg-red-100 text-red-700",
  high: "bg-amber-100 text-amber-700",
  medium: "bg-blue-100 text-blue-700",
  low: "bg-slate-100 text-slate-600"
};

export default function PatientSelector({ value, onChange }: PatientSelectorProps) {
  const [patients, setPatients] = useState<Patient[]>([]);
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchPatients().then(setPatients).catch(() => setPatients([]));
  }, []);

  useEffect(() => {
    function onClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  const selected = useMemo(() => patients.find((p) => p.patient_id === value) ?? null, [patients, value]);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    if (!term) return patients;
    return patients.filter(
      (p) =>
        p.patient_id.toLowerCase().includes(term) ||
        p.conditions.some((c) => humanize(c).toLowerCase().includes(term)) ||
        p.gender.toLowerCase().includes(term) ||
        humanize(p.insurance_type).toLowerCase().includes(term)
    );
  }, [patients, search]);

  return (
    <div className="grid gap-3">
      <div ref={containerRef} className="relative">
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">Patient</label>
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          className="flex h-10 w-full items-center justify-between rounded-md border border-line bg-white px-3 text-sm text-ink outline-none hover:border-ocean focus:border-ocean"
        >
          <span className={selected ? "font-medium" : "text-slate-400"}>
            {selected ? `${selected.patient_id} · ${selected.age}${selected.gender} · ${humanize(selected.conditions[0] ?? "")}` : "Select a patient"}
          </span>
          <ChevronDown size={16} className={`text-slate-400 transition ${open ? "rotate-180" : ""}`} aria-hidden />
        </button>

        {open ? (
          <div className="absolute z-20 mt-1 w-full overflow-hidden rounded-md border border-line bg-white shadow-lg">
            <div className="flex items-center gap-2 border-b border-line px-3 py-2">
              <Search size={15} className="text-slate-400" aria-hidden />
              <input
                autoFocus
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search by ID, condition, insurance..."
                className="w-full text-sm outline-none placeholder:text-slate-400"
              />
              {search ? (
                <button type="button" onClick={() => setSearch("")} aria-label="Clear search">
                  <X size={14} className="text-slate-400 hover:text-slate-600" />
                </button>
              ) : null}
            </div>
            <ul className="max-h-72 overflow-y-auto py-1">
              {filtered.length === 0 ? (
                <li className="px-3 py-3 text-sm text-slate-500">No patients match “{search}”.</li>
              ) : (
                filtered.map((p) => (
                  <li key={p.patient_id}>
                    <button
                      type="button"
                      onClick={() => {
                        onChange(p.patient_id);
                        setOpen(false);
                        setSearch("");
                      }}
                      className={`flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm hover:bg-blue-50 ${
                        p.patient_id === value ? "bg-blue-50" : ""
                      }`}
                    >
                      <span>
                        <span className="font-medium text-ink">{p.patient_id}</span>
                        <span className="text-slate-500"> · {p.age}{p.gender} · {p.conditions.map(humanize).slice(0, 2).join(", ")}</span>
                      </span>
                      <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${RISK_TONE[p.risk_score]}`}>{p.risk_score}</span>
                    </button>
                  </li>
                ))
              )}
            </ul>
          </div>
        ) : null}
      </div>

      {selected ? <PatientInfoCard patient={selected} /> : null}
    </div>
  );
}

function PatientInfoCard({ patient }: { patient: Patient }) {
  return (
    <div className="rounded-lg border border-line bg-white p-4">
      <div className="flex items-center justify-between">
        <div className="text-sm font-semibold text-ink">
          {patient.patient_id} · {patient.age}{patient.gender}
        </div>
        <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${RISK_TONE[patient.risk_score]}`}>{patient.risk_score} risk</span>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5">
        {patient.conditions.map((c) => (
          <span key={c} className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-700">{humanize(c)}</span>
        ))}
      </div>

      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
        {Object.entries(patient.recent_labs).map(([label, val]) => (
          <div key={label} className="flex justify-between border-b border-dashed border-slate-100 py-0.5">
            <dt className="text-slate-500">{label}</dt>
            <dd className="font-medium text-ink">{String(val)}</dd>
          </div>
        ))}
      </dl>

      <div className="mt-3">
        <div className="text-xs font-medium uppercase tracking-wide text-slate-500">Medications</div>
        <ul className="mt-1 grid gap-0.5 text-xs text-slate-700">
          {patient.current_medications.map((m) => (
            <li key={m.name}>
              {m.name} {m.dose} · {humanize(m.frequency)}
            </li>
          ))}
        </ul>
      </div>

      <div className="mt-3 flex justify-between text-xs text-slate-500">
        <span>Insurance: {humanize(patient.insurance_type)}</span>
        <span>Last visit: {patient.last_visit_date}</span>
      </div>
    </div>
  );
}
