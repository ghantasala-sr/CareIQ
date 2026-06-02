import { ArrowUpDown } from "lucide-react";
import { useMemo, useState } from "react";
import type { CareGap } from "../../types";

interface CareGapTableProps {
  gaps: CareGap[];
  onSelect: (gap: CareGap) => void;
}

type SortKey = "priority" | "risk_score" | "days_overdue";

const priorityRank = { critical: 0, urgent: 1, routine: 2 };
const riskRank = { critical: 0, high: 1, medium: 2, low: 3 };

export default function CareGapTable({ gaps, onSelect }: CareGapTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>("priority");
  const sorted = useMemo(() => {
    return [...gaps].sort((a, b) => {
      if (sortKey === "priority") return priorityRank[a.priority] - priorityRank[b.priority] || b.days_overdue - a.days_overdue;
      if (sortKey === "risk_score") return riskRank[a.risk_score] - riskRank[b.risk_score] || b.days_overdue - a.days_overdue;
      return b.days_overdue - a.days_overdue;
    });
  }, [gaps, sortKey]);

  return (
    <div className="overflow-hidden rounded-lg border border-line bg-white">
      <table className="w-full border-collapse text-sm">
        <thead className="bg-slate-50 text-left text-slate-600">
          <tr>
            <th className="px-4 py-3">Patient</th>
            <th className="px-4 py-3">Conditions</th>
            <SortableHeader label="Gap" active={false} onClick={() => undefined} />
            <SortableHeader label="Priority" active={sortKey === "priority"} onClick={() => setSortKey("priority")} />
            <SortableHeader label="Risk" active={sortKey === "risk_score"} onClick={() => setSortKey("risk_score")} />
            <SortableHeader label="Days" active={sortKey === "days_overdue"} onClick={() => setSortKey("days_overdue")} />
            <th className="px-4 py-3">Coordinator</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((gap) => (
            <tr key={gap.gap_id} className="cursor-pointer border-t border-line transition hover:bg-blue-50/60" onClick={() => onSelect(gap)}>
              <td className="px-4 py-3 font-semibold text-ink">
                {gap.patient_id}
                <span className="ml-2 font-normal text-slate-500">{gap.patient_age}</span>
              </td>
              <td className="max-w-72 px-4 py-3 text-slate-600">{gap.conditions.join(", ").replaceAll("_", " ")}</td>
              <td className="px-4 py-3 text-slate-700">{gap.gap_type.replaceAll("_", " ")}</td>
              <td className="px-4 py-3"><PriorityBadge priority={gap.priority} /></td>
              <td className="px-4 py-3 capitalize text-slate-700">{gap.risk_score}</td>
              <td className="px-4 py-3 font-medium text-ink">{gap.days_overdue}</td>
              <td className="px-4 py-3 text-slate-600">{gap.assigned_coordinator}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SortableHeader({ label, active, onClick }: { label: string; active: boolean; onClick: () => void }) {
  return (
    <th className="px-4 py-3">
      <button type="button" onClick={onClick} className={`flex items-center gap-1 font-semibold ${active ? "text-ocean" : "text-slate-600"}`}>
        {label}
        <ArrowUpDown size={14} aria-hidden />
      </button>
    </th>
  );
}

function PriorityBadge({ priority }: { priority: CareGap["priority"] }) {
  const style = priority === "critical" ? "bg-red-50 text-red-700" : priority === "urgent" ? "bg-amber-50 text-amber-700" : "bg-slate-100 text-slate-700";
  return <span className={`rounded-md px-2 py-1 text-xs font-semibold uppercase ${style}`}>{priority}</span>;
}
