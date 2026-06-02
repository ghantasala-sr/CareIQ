import { useEffect, useState } from "react";
import { fetchDashboard } from "../api/client";
import type { DashboardSummary, Role } from "../types";

export function useDashboard(role: Role) {
  const [dashboard, setDashboard] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    async function load() {
      setLoading(true);
      const data = await fetchDashboard(role);
      if (mounted) {
        setDashboard(data);
        setLoading(false);
      }
    }
    load();
    const timer = window.setInterval(load, 300000);
    return () => {
      mounted = false;
      window.clearInterval(timer);
    };
  }, [role]);

  return { dashboard, loading };
}
