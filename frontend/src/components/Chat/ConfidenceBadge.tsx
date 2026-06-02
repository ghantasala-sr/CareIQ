import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import type { ConfidenceTier } from "../../types";

const styles = {
  verified: "bg-green-50 text-green-800 border-green-200",
  partial: "bg-amber-50 text-amber-800 border-amber-200",
  insufficient: "bg-red-50 text-red-800 border-red-200"
};

const labels = {
  verified: "Verified - grounded in source data",
  partial: "Partial - verify before acting",
  insufficient: "Insufficient data - do not rely"
};

export default function ConfidenceBadge({ tier, reason }: { tier: ConfidenceTier; reason: string }) {
  const Icon = tier === "verified" ? CheckCircle2 : tier === "partial" ? AlertTriangle : XCircle;
  return (
    <div className={`inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium ${styles[tier]}`} title={reason}>
      <Icon size={16} aria-hidden />
      {labels[tier]}
    </div>
  );
}
