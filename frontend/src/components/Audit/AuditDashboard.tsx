import { AlertTriangle, Clock, Database, RefreshCw, ShieldCheck } from "lucide-react";
import type { AuditRecord, AuditSummary } from "../../types";

interface AuditDashboardProps {
  audit: AuditSummary | null;
  loading: boolean;
  onRefresh?: () => void;
}

function RefreshButton({ loading, onRefresh }: { loading: boolean; onRefresh: () => void }) {
  return (
    <button
      type="button"
      onClick={onRefresh}
      disabled={loading}
      className="inline-flex items-center gap-2 rounded-md border border-line bg-white px-3 py-2 text-sm font-medium text-slate-700 transition hover:border-ocean hover:text-ocean disabled:opacity-50"
      title="Refresh audit trail"
    >
      <RefreshCw size={15} className={loading ? "animate-spin" : ""} aria-hidden />
      {loading ? "Refreshing…" : "Refresh"}
    </button>
  );
}

export default function AuditDashboard({ audit, loading, onRefresh }: AuditDashboardProps) {
  if (loading && !audit) {
    return <section className="soft-panel rounded-lg p-6 text-slate-600">Loading audit trail...</section>;
  }

  if (!audit || !Array.isArray(audit.records)) {
    return (
      <section className="soft-panel rounded-lg p-6">
        <div className="flex items-center justify-between text-slate-600">
          <span>No audit records yet.</span>
          {onRefresh ? <RefreshButton loading={loading} onRefresh={onRefresh} /> : null}
        </div>
      </section>
    );
  }

  return (
    <section className="grid gap-5">
      <div className="grid gap-3 md:grid-cols-5">
        <Metric icon={Database} label="Queries" value={audit.total_queries} />
        <Metric icon={ShieldCheck} label="Verified" value={audit.verified} tone="green" />
        <Metric icon={AlertTriangle} label="Partial" value={audit.partial} tone="amber" />
        <Metric icon={AlertTriangle} label="PHI events" value={audit.phi_events} tone="red" />
        <Metric icon={Clock} label="Avg ms" value={audit.average_response_time_ms} />
      </div>

      <div className="soft-panel rounded-lg p-5">
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-ink">Governance audit trail</h2>
            <p className="text-sm text-slate-600">Every query records role, patient context use, confidence tier, retrieval namespaces, PHI detection, and response time.</p>
            <p className="mt-1 text-xs text-slate-400">Auto-refreshes every 15s · BigQuery rows are queryable a few seconds after a query.</p>
          </div>
          {onRefresh ? <RefreshButton loading={loading} onRefresh={onRefresh} /> : null}
        </div>
        <div className="overflow-hidden rounded-lg border border-line bg-white">
          <table className="w-full border-collapse text-sm">
            <thead className="bg-slate-50 text-left text-slate-600">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Query</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Patient</th>
                <th className="px-4 py-3">Confidence</th>
                <th className="px-4 py-3">Retrieval</th>
                <th className="px-4 py-3">PHI</th>
                <th className="px-4 py-3">Latency</th>
              </tr>
            </thead>
            <tbody>
              {audit.records.map((record) => (
                <AuditRow key={record.query_id} record={record} />
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}

function AuditRow({ record }: { record: AuditRecord }) {
  return (
    <tr className="border-t border-line align-top">
      <td className="whitespace-nowrap px-4 py-3 text-slate-500">{new Date(record.timestamp).toLocaleTimeString()}</td>
      <td className="max-w-96 px-4 py-3 text-slate-800">{record.query_text}</td>
      <td className="px-4 py-3 capitalize text-slate-600">{record.user_role.replace("_", " ")}</td>
      <td className="px-4 py-3 font-medium text-ink">{record.patient_id ?? "-"}</td>
      <td className="px-4 py-3">
        <span className={`rounded-md px-2 py-1 text-xs font-semibold uppercase ${tierStyle(record.confidence_tier)}`}>{record.confidence_tier}</span>
      </td>
      <td className="max-w-64 px-4 py-3 text-slate-600">{(record.namespaces_queried ?? []).join(", ").replaceAll("_", " ")}</td>
      <td className="px-4 py-3">{record.phi_detected_in_query ? <span className="text-red-700">Detected</span> : <span className="text-slate-500">Clear</span>}</td>
      <td className="px-4 py-3 text-slate-700">{record.response_time_ms}ms</td>
    </tr>
  );
}

function Metric({ icon: Icon, label, value, tone = "blue" }: { icon: typeof Database; label: string; value: number; tone?: "blue" | "green" | "amber" | "red" }) {
  const tones = {
    blue: "text-ocean",
    green: "text-green-700",
    amber: "text-amber-700",
    red: "text-red-700"
  };
  return (
    <div className="soft-panel rounded-lg p-5">
      <div className="flex items-center gap-2 text-sm text-slate-500">
        <Icon size={16} aria-hidden />
        {label}
      </div>
      <div className={`mt-2 text-3xl font-semibold ${tones[tone]}`}>{value}</div>
    </div>
  );
}

function tierStyle(tier: string) {
  if (tier === "verified") return "bg-green-50 text-green-700";
  if (tier === "partial") return "bg-amber-50 text-amber-700";
  return "bg-red-50 text-red-700";
}
