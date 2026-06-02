import { ClipboardList, MessageSquareText, Radar } from "lucide-react";
import type { Mode } from "../../types";

interface ModeToggleProps {
  mode: Mode;
  onChange: (mode: Mode) => void;
}

export default function ModeToggle({ mode, onChange }: ModeToggleProps) {
  return (
    <div className="flex rounded-md border border-line bg-white p-1" aria-label="Current mode">
      <button
        type="button"
        onClick={() => onChange("ask")}
        className={`flex h-9 items-center gap-2 rounded px-3 text-sm font-medium transition ${
          mode === "ask" ? "bg-ink text-white" : "text-slate-600 hover:bg-slate-50"
        }`}
      >
        <MessageSquareText size={16} aria-hidden />
        Ask
      </button>
      <button
        type="button"
        onClick={() => onChange("surface")}
        className={`flex h-9 items-center gap-2 rounded px-3 text-sm font-medium transition ${
          mode === "surface" ? "bg-ink text-white" : "text-slate-600 hover:bg-slate-50"
        }`}
      >
        <Radar size={16} aria-hidden />
        Surface
      </button>
      <button
        type="button"
        onClick={() => onChange("audit")}
        className={`flex h-9 items-center gap-2 rounded px-3 text-sm font-medium transition ${
          mode === "audit" ? "bg-ink text-white" : "text-slate-600 hover:bg-slate-50"
        }`}
      >
        <ClipboardList size={16} aria-hidden />
        Audit
      </button>
    </div>
  );
}
