import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";

interface SeriesPoint {
  date: string;
  value: number;
  ok: boolean;
}
interface Series {
  name: string;
  color: string;
  target?: number | null;
  target_label?: string | null;
  points: SeriesPoint[];
}
interface VitalChart {
  title: string;
  unit: string;
  y_label: string;
  reference?: { low: number; high: number; label: string } | null;
  series: Series[];
  latest: number | string;
  trend: string;
  interpretation: string;
}

const TREND_TONE: Record<string, string> = {
  improving: "bg-emerald-100 text-emerald-700",
  worsening: "bg-red-100 text-red-700",
  stable: "bg-slate-100 text-slate-600"
};

export default function VitalsTrendChart({ charts }: { charts: VitalChart[] }) {
  if (!charts?.length) return null;
  return (
    <div className="grid gap-4">
      {charts.map((chart, index) => (
        <SingleChart key={`${chart.title}-${index}`} chart={chart} />
      ))}
    </div>
  );
}

function SingleChart({ chart }: { chart: VitalChart }) {
  const dates = chart.series[0]?.points.map((p) => p.date) ?? [];
  const rows = dates.map((date, i) => {
    const row: Record<string, number | string | boolean> = { date };
    chart.series.forEach((s) => {
      const point = s.points[i];
      if (point) {
        row[s.name] = point.value;
        row[`${s.name}__ok`] = point.ok;
      }
    });
    return row;
  });

  return (
    <div className="rounded-lg border border-line bg-white p-4">
      <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-sm font-semibold text-ink">{chart.title}</h4>
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500">Latest: <strong className="text-ink">{chart.latest}{typeof chart.latest === "number" ? ` ${chart.unit}` : ""}</strong></span>
          <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${TREND_TONE[chart.trend] ?? TREND_TONE.stable}`}>{chart.trend}</span>
        </div>
      </div>

      <div className="h-64 w-full">
        <ResponsiveContainer>
          <LineChart data={rows} margin={{ top: 10, right: 16, bottom: 24, left: 8 }}>
            <CartesianGrid stroke="#EEF2F6" vertical={false} />
            <XAxis dataKey="date" tick={{ fontSize: 11 }} label={{ value: "Date", position: "insideBottom", offset: -12, fontSize: 11, fill: "#94a3b8" }} />
            <YAxis
              tick={{ fontSize: 11 }}
              label={{ value: chart.y_label || chart.unit, angle: -90, position: "insideLeft", fontSize: 11, fill: "#94a3b8", style: { textAnchor: "middle" } }}
            />
            <Tooltip formatter={(value: number, name: string) => [`${value} ${chart.unit}`, name]} />
            <Legend wrapperStyle={{ fontSize: 11 }} />

            {chart.reference ? (
              <ReferenceArea
                y1={chart.reference.low}
                y2={chart.reference.high}
                fill="#bbf7d0"
                fillOpacity={0.35}
                ifOverflow="extendDomain"
                label={{ value: chart.reference.label, position: "insideTopRight", fontSize: 10, fill: "#16a34a" }}
              />
            ) : null}

            {chart.series.map((s) =>
              s.target != null ? (
                <ReferenceLine
                  key={`${s.name}-target`}
                  y={s.target}
                  stroke={s.color}
                  strokeDasharray="5 4"
                  ifOverflow="extendDomain"
                  label={{ value: s.target_label ?? `target ${s.target}`, position: "right", fontSize: 9, fill: s.color }}
                />
              ) : null
            )}

            {chart.series.map((s) => (
              <Line
                key={s.name}
                type="monotone"
                dataKey={s.name}
                stroke={s.color}
                strokeWidth={2}
                isAnimationActive={false}
                dot={(props: any) => {
                  const ok = props.payload?.[`${s.name}__ok`];
                  return (
                    <circle
                      key={`${s.name}-${props.index}`}
                      cx={props.cx}
                      cy={props.cy}
                      r={4}
                      fill={ok ? "#16a34a" : "#dc2626"}
                      stroke="#fff"
                      strokeWidth={1}
                    />
                  );
                }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>

      <p className="mt-1 text-xs text-slate-600">{chart.interpretation}</p>
      <div className="mt-1 flex gap-3 text-[10px] text-slate-400">
        <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-emerald-600 align-middle" />at/within target</span>
        <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-red-600 align-middle" />outside target</span>
        {chart.reference ? <span><span className="mr-1 inline-block h-2 w-2 bg-green-200 align-middle" />normal range</span> : null}
        <span>— — target line</span>
      </div>
    </div>
  );
}
