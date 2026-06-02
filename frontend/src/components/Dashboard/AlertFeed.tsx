import { Activity } from "lucide-react";
import { useEffect, useState } from "react";
import type { CareGap } from "../../types";

export default function AlertFeed() {
  const [alerts, setAlerts] = useState<CareGap[]>([]);

  useEffect(() => {
    const source = new EventSource("/alerts");
    source.addEventListener("care_gap", (event) => {
      const next = JSON.parse((event as MessageEvent).data) as CareGap;
      setAlerts((current) => [next, ...current.filter((item) => item.gap_id !== next.gap_id)].slice(0, 3));
    });
    source.onerror = () => source.close();
    return () => source.close();
  }, []);

  return (
    <aside className="fixed bottom-5 right-5 z-30 hidden w-80 rounded-lg border border-line bg-white p-4 shadow-2xl lg:block">
      <div className="flex items-center gap-2 text-sm font-semibold text-ink">
        <Activity size={16} aria-hidden />
        Live alert feed
      </div>
      <div className="mt-3 grid gap-2">
        {alerts.length ? alerts.map((alert) => (
          <div key={alert.gap_id} className="rounded-md bg-slate-50 p-3 text-sm">
            <div className="font-semibold text-ink">{alert.patient_id} - {alert.priority}</div>
            <div className="mt-1 text-slate-600">{alert.suggested_action}</div>
          </div>
        )) : <div className="text-sm text-slate-500">Waiting for alerts...</div>}
      </div>
    </aside>
  );
}
