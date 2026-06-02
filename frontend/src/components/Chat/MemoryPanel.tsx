import { Brain, RefreshCw, Trash2 } from "lucide-react";
import type { MemorySnapshot } from "../../types";

interface MemoryPanelProps {
  memory: MemorySnapshot | null;
  onRefresh: () => void;
  onClear: () => void;
}

export default function MemoryPanel({ memory, onRefresh, onClear }: MemoryPanelProps) {
  const turns = memory?.turns ?? [];
  return (
    <div className="rounded-lg border border-line bg-white p-4">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-ink">
          <Brain size={16} aria-hidden />
          Chat memory
        </div>
        <div className="flex items-center gap-1">
          <button type="button" onClick={onRefresh} className="grid h-8 w-8 place-items-center rounded-md text-slate-500 hover:bg-slate-50" title="Refresh memory">
            <RefreshCw size={15} aria-hidden />
          </button>
          <button type="button" onClick={onClear} className="grid h-8 w-8 place-items-center rounded-md text-slate-500 hover:bg-red-50 hover:text-red-700" title="Clear memory">
            <Trash2 size={15} aria-hidden />
          </button>
        </div>
      </div>
      <div className="mt-3 grid gap-2 text-sm">
        <div className="flex justify-between rounded-md bg-slate-50 px-3 py-2">
          <span className="text-slate-500">Active patient</span>
          <span className="font-medium text-ink">{memory?.active_patient_id ?? "None"}</span>
        </div>
        <div className="flex justify-between rounded-md bg-slate-50 px-3 py-2">
          <span className="text-slate-500">Remembered turns</span>
          <span className="font-medium text-ink">{memory?.turn_count ?? 0}</span>
        </div>
      </div>
      <div className="mt-3 max-h-48 overflow-auto rounded-md border border-line">
        {turns.length ? turns.slice(-5).map((turn, index) => (
          <div key={`${turn.timestamp}-${index}`} className="border-t border-line first:border-t-0 px-3 py-2 text-xs">
            <div className="font-semibold capitalize text-slate-600">{turn.role}{turn.patient_id ? ` - ${turn.patient_id}` : ""}</div>
            <div className="mt-1 line-clamp-2 text-slate-500">{turn.content}</div>
          </div>
        )) : <div className="px-3 py-3 text-xs text-slate-500">No remembered turns yet.</div>}
      </div>
    </div>
  );
}
