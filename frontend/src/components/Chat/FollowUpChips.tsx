import { CornerDownLeft } from "lucide-react";

interface FollowUpChipsProps {
  queries: string[];
  onSelect: (query: string) => void;
}

export default function FollowUpChips({ queries, onSelect }: FollowUpChipsProps) {
  if (!queries.length) return null;
  return (
    <div className="grid gap-2">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-400">Suggested follow-ups · click to ask</div>
      <div className="flex flex-wrap gap-2">
        {queries.map((query) => (
          <button
            key={query}
            type="button"
            onClick={() => onSelect(query)}
            className="group inline-flex items-center gap-2 rounded-md border border-line bg-white px-3 py-2 text-left text-sm text-slate-700 transition hover:border-ocean hover:bg-blue-50 hover:text-ocean"
          >
            {query}
            <CornerDownLeft size={13} className="shrink-0 text-slate-300 transition group-hover:text-ocean" aria-hidden />
          </button>
        ))}
      </div>
    </div>
  );
}
