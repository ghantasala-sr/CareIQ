import { ArrowRight, Lock, Stethoscope, Users } from "lucide-react";
import type { CareGap, DashboardSummary, Role } from "../../types";
import BarChart from "../Visualizations/BarChart";
import CareGapTable from "./CareGapTable";

interface CareGapDashboardProps {
  role: Role;
  dashboard: DashboardSummary | null;
  loading: boolean;
  onSelectGap: (gap: CareGap) => void;
  onGoToAsk: () => void;
  onSwitchRole: () => void;
}

export default function CareGapDashboard({ role, dashboard, loading, onSelectGap, onGoToAsk, onSwitchRole }: CareGapDashboardProps) {
  if (loading || !dashboard) {
    return <section className="soft-panel rounded-lg p-6 text-slate-600">Loading care gaps...</section>;
  }

  if (dashboard.restricted) {
    return <RestrictedSurface onGoToAsk={onGoToAsk} onSwitchRole={onSwitchRole} />;
  }

  const chartData = Object.entries(dashboard.by_gap_type).map(([name, value]) => ({
    name: name.replaceAll("_", " "),
    value
  }));

  return (
    <section className="grid gap-5">
      <div className="flex items-center gap-2 rounded-lg border border-teal-200 bg-teal-50 px-4 py-2 text-sm text-teal-800">
        <Users size={16} aria-hidden />
        <span><strong>Care Coordinator view</strong> · population care-gap surfacing across the panel.</span>
      </div>
      <div className="grid gap-3 md:grid-cols-4">
        <Metric label="Total flagged" value={dashboard.total_flagged} />
        <Metric label="Critical" value={dashboard.critical} tone="red" />
        <Metric label="Urgent" value={dashboard.urgent} tone="amber" />
        <Metric label="Routine" value={dashboard.routine} tone="slate" />
      </div>
      <div className="soft-panel rounded-lg p-5">
        <div className="mb-4 flex items-end justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-ink">Gaps by type</h2>
            <p className="text-sm text-slate-600">Updated {new Date(dashboard.updated_at).toLocaleTimeString()}</p>
          </div>
        </div>
        <BarChart data={chartData} />
      </div>
      <div className="soft-panel rounded-lg p-5">
        <div className="mb-4">
          <h2 className="text-lg font-semibold text-ink">Patient outreach queue</h2>
          <p className="text-sm text-slate-600">Click a row to open Ask mode with patient context loaded.</p>
        </div>
        <CareGapTable gaps={dashboard.care_gaps} onSelect={onSelectGap} />
      </div>
    </section>
  );
}

function RestrictedSurface({ onGoToAsk, onSwitchRole }: { onGoToAsk: () => void; onSwitchRole: () => void }) {
  return (
    <section className="grid gap-5">
      <div className="soft-panel grid gap-3 rounded-lg p-6">
        <div className="flex items-center gap-2 text-amber-700">
          <Lock size={18} aria-hidden />
          <h2 className="text-lg font-semibold">Surface is a Care Coordinator capability</h2>
        </div>
        <p className="text-sm text-slate-600">
          Population care-gap surfacing is governed by role-based access control. As a <strong>Clinician</strong>,
          your workspace is patient-level clinical decision support — not the population outreach queue.
        </p>
        <div className="flex flex-wrap gap-3 pt-1">
          <button onClick={onGoToAsk} className="inline-flex items-center gap-2 rounded-md bg-ocean px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
            Go to Ask (clinical decision support) <ArrowRight size={15} />
          </button>
          <button onClick={onSwitchRole} className="inline-flex items-center gap-2 rounded-md border border-line bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
            <Users size={15} /> Switch to Care Coordinator
          </button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <RoleCard
          icon={<Stethoscope size={18} />}
          title="Clinician"
          tone="blue"
          points={["Patient-level clinical decision support", "Dosing & monitoring guidance", "Payer documentation drafting", "Per-patient, PHI-minimized retrieval"]}
        />
        <RoleCard
          icon={<Users size={18} />}
          title="Care Coordinator"
          tone="teal"
          points={["Population care-gap dashboard (47 flagged)", "Outreach queue sorted by risk", "Call prep & escalation screens", "No prescribing — routes to clinician"]}
        />
      </div>
    </section>
  );
}

function RoleCard({ icon, title, tone, points }: { icon: React.ReactNode; title: string; tone: "blue" | "teal"; points: string[] }) {
  const tones = { blue: "border-blue-200 bg-blue-50 text-blue-800", teal: "border-teal-200 bg-teal-50 text-teal-800" };
  return (
    <div className={`rounded-lg border p-5 ${tones[tone]}`}>
      <div className="flex items-center gap-2 font-semibold">{icon}{title}</div>
      <ul className="mt-3 grid gap-1.5 text-sm">
        {points.map((p) => <li key={p}>· {p}</li>)}
      </ul>
    </div>
  );
}

function Metric({ label, value, tone = "blue" }: { label: string; value: number; tone?: "blue" | "red" | "amber" | "slate" }) {
  const tones = {
    blue: "text-ocean",
    red: "text-red-700",
    amber: "text-amber-700",
    slate: "text-slate-700"
  };
  return (
    <div className="soft-panel rounded-lg p-5">
      <div className="text-sm text-slate-500">{label}</div>
      <div className={`mt-2 text-3xl font-semibold ${tones[tone]}`}>{value}</div>
    </div>
  );
}
