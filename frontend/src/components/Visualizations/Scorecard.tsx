export default function Scorecard({ config }: { config?: Record<string, any> | null }) {
  const metrics = config?.metrics ?? [];
  if (!metrics.length) return null;
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {metrics.map((metric: any) => (
        <div key={metric.label} className="rounded-lg border border-line bg-white p-4">
          <div className="text-sm text-slate-500">{metric.label}</div>
          <div className="mt-1 text-2xl font-semibold text-ink">{metric.value}</div>
          <div className="mt-2 text-xs font-medium uppercase text-slate-500">{metric.status}</div>
        </div>
      ))}
    </div>
  );
}
