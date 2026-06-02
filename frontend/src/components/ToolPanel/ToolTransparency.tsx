import { CheckCircle2, Search } from "lucide-react";

const labels: Record<string, string> = {
  clinical_knowledge: "Searching clinical guidelines",
  payer_guidelines: "Checking payer requirements",
  patient_context: "Loading patient context",
  tavily: "Searching live guidelines",
  rbac: "Applying retrieval-time RBAC"
};

export default function ToolTransparency({ tools, loading }: { tools: string[]; loading: boolean }) {
  const visibleTools = tools.length ? tools : loading ? ["clinical_knowledge", "payer_guidelines", "patient_context"] : [];
  return (
    <aside className="soft-panel rounded-lg p-4">
      <div className="flex items-center gap-2 text-sm font-semibold text-ink">
        <Search size={16} aria-hidden />
        {loading ? "Thinking..." : "Tool trace"}
      </div>
      <div className="mt-3 grid gap-2">
        {visibleTools.map((tool) => (
          <div key={tool} className="flex items-center justify-between gap-3 text-sm text-slate-600">
            <span>{labels[tool] ?? tool}</span>
            <CheckCircle2 className="text-teal-600" size={16} aria-hidden />
          </div>
        ))}
      </div>
    </aside>
  );
}
