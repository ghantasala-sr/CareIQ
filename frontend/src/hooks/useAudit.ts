import { useCallback, useEffect, useRef, useState } from "react";
import { fetchAudit } from "../api/client";
import type { AuditSummary } from "../types";

export function useAudit(enabled: boolean) {
  const [audit, setAudit] = useState<AuditSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const mountedRef = useRef(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchAudit();
      if (mountedRef.current) setAudit(data);
    } finally {
      if (mountedRef.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (!enabled) return;
    refresh();
    const timer = window.setInterval(refresh, 15000);
    return () => window.clearInterval(timer);
  }, [enabled, refresh]);

  return { audit, loading, refresh };
}
