import { AlertTriangle, BadgeCheck, Calculator, Quote, ShieldAlert, ShieldCheck, ShieldX } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { AgentResponse, Calculation, SourcePassage } from "../../types";
import CitationPanel from "./CitationPanel";
import ConfidenceBadge from "./ConfidenceBadge";
import FollowUpChips from "./FollowUpChips";
import ProgressBars from "../Visualizations/ProgressBars";
import Scorecard from "../Visualizations/Scorecard";
import VitalsTrendChart from "../Visualizations/VitalsTrendChart";

interface MessageRendererProps {
  response: AgentResponse;
  onFollowUp: (query: string) => void;
}

const GUARDRAIL_LABELS: Record<string, string> = {
  prompt_injection: "Blocked: prompt injection",
  phi_exfiltration: "Blocked: bulk PHI export",
  out_of_scope: "Blocked: out of scope",
  safety_disclaimer: "Safety disclaimer applied",
  confidence_gating: "Confidence gated"
};

export default function MessageRenderer({ response, onFollowUp }: MessageRendererProps) {
  if (response.blocked) {
    return (
      <div className="grid gap-3">
        <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4">
          <ShieldX size={18} className="mt-0.5 shrink-0 text-red-600" aria-hidden />
          <div>
            <div className="text-sm font-semibold text-red-800">Request blocked by guardrails</div>
            <p className="mt-1 leading-6 text-red-900">{response.final_response}</p>
          </div>
        </div>
        <GuardrailBadges applied={response.guardrails_applied} />
        <FollowUpChips queries={response.suggested_queries} onSelect={onFollowUp} />
      </div>
    );
  }

  return (
    <div className="grid gap-4">
      <Markdown text={response.final_response} />

      <Calculations items={response.calculations} />

      {response.payer_guidance ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <div className="text-sm font-semibold text-amber-900">Payer guidance</div>
          <div className="mt-2 text-amber-950">
            <Markdown text={response.payer_guidance} />
          </div>
        </div>
      ) : null}

      <Visualization response={response} />
      <GroundingBadge score={response.grounding_score} unsupported={response.unsupported_claims} />
      <ConfidenceBadge tier={response.confidence_tier} reason={response.confidence_reason} />

      {response.safety_notice ? (
        <div className="flex items-start gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
          <AlertTriangle size={14} className="mt-0.5 shrink-0 text-slate-400" aria-hidden />
          <span>{response.safety_notice}</span>
        </div>
      ) : null}

      <GuardrailBadges applied={response.guardrails_applied} phiDetected={response.phi_detected} />
      <SourceViewer passages={response.source_passages} />
      <CitationPanel citations={response.citations} />
      <FollowUpChips queries={response.suggested_queries} onSelect={onFollowUp} />
    </div>
  );
}

const CALC_LABELS: Record<string, string> = {
  ckd_epi_egfr: "eGFR (CKD-EPI 2021)",
  cockcroft_gault_crcl: "Creatinine clearance",
  cha2ds2_vasc: "CHA₂DS₂-VASc",
  bmi: "BMI",
  drug_interaction_check: "Drug interaction check",
  fda_drug_lookup: "FDA drug label"
};

function Calculations({ items }: { items: Calculation[] }) {
  if (!items?.length) return null;
  return (
    <div className="grid gap-2 rounded-lg border border-violet-200 bg-violet-50 p-4">
      <div className="flex items-center gap-2 text-sm font-semibold text-violet-900">
        <Calculator size={15} aria-hidden />
        Computed (agentic tools)
      </div>
      {items.map((calc, index) => (
        <div key={`${calc.name}-${index}`} className="rounded-md bg-white/70 px-3 py-2">
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium uppercase tracking-wide text-violet-700">
              {CALC_LABELS[calc.name] ?? calc.name}
            </span>
            {calc.source ? (
              <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-indigo-700">
                via {calc.source.replace(/^MCP:\s*/, "MCP · ")}
              </span>
            ) : null}
          </div>
          <div className="text-sm font-semibold text-ink">{calc.result}</div>
          {calc.detail ? <div className="mt-0.5 text-xs text-slate-600">{calc.detail}</div> : null}
        </div>
      ))}
    </div>
  );
}

function SourceViewer({ passages }: { passages: SourcePassage[] }) {
  if (!passages?.length) return null;
  return (
    <details className="rounded-lg border border-line bg-white p-3" open>
      <summary className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-ink">
        <Quote size={14} className="text-ocean" aria-hidden />
        Sources · {passages.length} grounding passage{passages.length === 1 ? "" : "s"}
      </summary>
      <div className="mt-2 grid gap-2">
        {passages.map((passage, index) => (
          <figure key={`${passage.doc_id}-${index}`} className="border-l-2 border-ocean/40 pl-3">
            <figcaption className="text-xs font-medium text-slate-500">
              {passage.source_name}
              {passage.doc_id ? ` · ${passage.doc_id}` : ""}
            </figcaption>
            <blockquote className="text-sm italic text-slate-700">“{passage.cited_text}”</blockquote>
          </figure>
        ))}
      </div>
    </details>
  );
}

function GuardrailBadges({ applied, phiDetected }: { applied: string[]; phiDetected?: boolean }) {
  const items = [...(applied ?? [])];
  if (phiDetected) items.push("phi_masked");
  if (items.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <ShieldCheck size={14} className="text-emerald-600" aria-hidden />
      {items.map((g) => (
        <span key={g} className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
          {g === "phi_masked" ? "PHI masked" : GUARDRAIL_LABELS[g] ?? g}
        </span>
      ))}
    </div>
  );
}

function GroundingBadge({ score, unsupported }: { score?: number | null; unsupported: string[] }) {
  if (score === null || score === undefined) return null;
  const pct = Math.round(score * 100);
  const weak = (unsupported?.length ?? 0) >= 1 && score < 1;
  const tone = score >= 0.8 ? "emerald" : score >= 0.5 ? "amber" : "red";
  const tones: Record<string, string> = {
    emerald: "border-emerald-200 bg-emerald-50 text-emerald-800",
    amber: "border-amber-200 bg-amber-50 text-amber-900",
    red: "border-red-200 bg-red-50 text-red-800"
  };
  return (
    <div className={`grid gap-2 rounded-md border px-3 py-2 text-xs ${tones[tone]}`}>
      <div className="flex items-center gap-2 font-semibold">
        {weak ? <ShieldAlert size={14} aria-hidden /> : <BadgeCheck size={14} aria-hidden />}
        Grounding {pct}% · clinical claims backed by a cited source
      </div>
      {unsupported?.length ? (
        <ul className="grid gap-1 pl-1">
          {unsupported.map((claim, index) => (
            <li key={index} className="flex gap-1.5">
              <span aria-hidden>⚠</span>
              <span className="italic">not cited: “{claim}”</span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

function Markdown({ text }: { text: string }) {
  return (
    <div className="prose-careiq leading-7 text-slate-800">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown>
    </div>
  );
}

function Visualization({ response }: { response: AgentResponse }) {
  if (response.viz_type === "vitals_trend") return <VitalsTrendChart charts={response.viz_config?.charts ?? []} />;
  if (response.viz_type === "scorecard") return <Scorecard config={response.viz_config} />;
  if (response.viz_type === "progress") return <ProgressBars config={response.viz_config} />;
  if (response.viz_type === "table") {
    const columns = response.viz_config?.columns ?? [];
    const rows = response.viz_config?.rows ?? [];
    return (
      <div className="overflow-hidden rounded-lg border border-line">
        <table className="w-full border-collapse bg-white text-sm">
          <thead className="bg-slate-50 text-left text-slate-600">
            <tr>{columns.map((column: string) => <th key={column} className="px-4 py-3 font-semibold">{column}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((row: string[], index: number) => (
              <tr key={index} className="border-t border-line">
                {row.map((cell) => <td key={cell} className="px-4 py-3 text-slate-700">{cell}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  return null;
}
