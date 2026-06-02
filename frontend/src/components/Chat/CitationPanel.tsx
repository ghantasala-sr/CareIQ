import type { Citation } from "../../types";

export default function CitationPanel({ citations }: { citations: Citation[] }) {
  if (!citations.length) return null;
  return (
    <div className="border-t border-line pt-3">
      <h3 className="text-xs font-semibold uppercase text-slate-500">Citations</h3>
      <div className="mt-2 grid gap-2">
        {citations.map((citation) => (
          <div key={`${citation.doc_id}-${citation.source_name}`} className="rounded-md bg-slate-50 px-3 py-2 text-sm text-slate-700">
            <span className="font-medium text-ink">{citation.source_name}</span>
            <span className="text-slate-500"> - {citation.doc_id} - updated {citation.last_updated}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
