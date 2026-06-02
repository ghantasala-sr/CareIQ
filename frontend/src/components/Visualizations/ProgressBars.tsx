export default function ProgressBars({ config }: { config?: Record<string, any> | null }) {
  const items = config?.items ?? [];
  if (!items.length) return null;
  return (
    <div className="grid gap-3">
      {items.map((item: any) => {
        const pct = Math.max(8, Math.min(100, (Number(item.value) / Number(item.target || 100)) * 100));
        return (
          <div key={item.label}>
            <div className="mb-1 flex justify-between text-sm">
              <span className="font-medium text-ink">{item.label}</span>
              <span className="text-slate-500">{item.value}</span>
            </div>
            <div className="h-2 rounded-full bg-slate-100">
              <div className="h-2 rounded-full bg-ocean" style={{ width: `${pct}%` }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}
