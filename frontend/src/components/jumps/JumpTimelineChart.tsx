"use client";

import { useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { LoadingCard } from "@/components/ui/LoadingCard";
import { getJumpTimeline, type JumpTimelinePoint } from "@/lib/api/jumps";
import { formatChartDate, formatDisplayDate } from "@/lib/date";
import { parseApiError } from "@/lib/utils";

type View = "heights" | "indices";
type IndexKey = "ie" | "ic" | "rsi" | "dri";

const INDEX_OPTIONS: Array<{ key: IndexKey; label: string }> = [
  { key: "ie", label: "IE" },
  { key: "ic", label: "IC" },
  { key: "rsi", label: "RSI" },
  { key: "dri", label: "DRI" },
];

const HEIGHT_LINES = [
  { key: "sj", name: "SJ", stroke: "#6366f1" },
  { key: "cmj", name: "CMJ", stroke: "#0ea5e9" },
  { key: "abk", name: "ABK", stroke: "#10b981" },
] as const;

function JumpChartTooltip({
  active,
  payload,
  label,
  unit,
}: {
  active?: boolean;
  payload?: Array<{ name?: string; value?: number | null; color?: string }>;
  label?: string;
  unit: string;
}) {
  if (!active || !payload?.length) return null;
  const rows = payload.filter((item) => item.value !== null && item.value !== undefined);
  if (rows.length === 0) return null;
  return (
    <div className="rounded-2xl border border-indigo-100 bg-white/95 px-4 py-3 shadow-xl shadow-indigo-100/40 backdrop-blur-sm">
      <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
        {label ? formatDisplayDate(label) : "Fecha"}
      </p>
      {rows.map((item) => (
        <p key={item.name} className="text-sm font-semibold leading-tight text-slate-800">
          <span className="mr-1" style={{ color: item.color }}>
            {item.name}
          </span>
          {item.value}
          <span className="ml-1 text-xs font-medium text-slate-500">{unit}</span>
        </p>
      ))}
    </div>
  );
}

export function JumpTimelineChart({ athleteId, refreshKey }: { athleteId: number; refreshKey: number }) {
  const [points, setPoints] = useState<JumpTimelinePoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<View>("heights");
  const [indexKey, setIndexKey] = useState<IndexKey>("ie");

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await getJumpTimeline(athleteId);
        if (!cancelled) setPoints(data);
      } catch (err: unknown) {
        if (!cancelled) {
          setPoints([]);
          setError(parseApiError(err, "No se pudo cargar el gráfico."));
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [athleteId, refreshKey]);

  const recordCount = useMemo(
    () =>
      points.reduce(
        (count, point) =>
          count + [point.sj, point.cmj, point.abk, point.dj_height].filter((value) => value !== null).length,
        0,
      ),
    [points],
  );

  const plotted = useMemo(() => {
    if (view === "heights") {
      return points.filter((point) => point.sj !== null || point.cmj !== null || point.abk !== null);
    }
    return points.filter((point) => point[indexKey] !== null);
  }, [points, view, indexKey]);

  const unit = view === "heights" ? "cm" : indexKey === "ie" || indexKey === "ic" ? "%" : "";
  const indexLabel = INDEX_OPTIONS.find((option) => option.key === indexKey)?.label ?? "IE";

  return (
    <section className="rounded-2xl border border-slate-100 bg-white p-6 shadow-sm">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-base font-semibold text-slate-700">Línea de tiempo</h2>
          <p className="mt-1 text-xs text-slate-500">
            Evolución de las alturas y los índices entre evaluaciones. Se necesitan al menos 2 fechas para ver la línea.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {(
            [
              ["heights", "Alturas"],
              ["indices", "Índices"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setView(key)}
              className={`rounded-lg px-4 py-2 text-sm font-medium transition ${
                view === key
                  ? "bg-indigo-600 text-white shadow-md shadow-indigo-200"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {view === "indices" ? (
        <div className="mb-4">
          <label htmlFor="jump-index-series" className="mb-1 block text-xs font-medium text-slate-500">
            Índice
          </label>
          <select
            id="jump-index-series"
            value={indexKey}
            onChange={(event) => setIndexKey(event.target.value as IndexKey)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900"
          >
            {INDEX_OPTIONS.map((option) => (
              <option key={option.key} value={option.key}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
      ) : null}

      {loading ? (
        <LoadingCard message="Cargando gráfico..." />
      ) : error ? (
        <div className="flex h-40 items-center justify-center text-sm text-red-600">{error}</div>
      ) : view === "heights" && recordCount < 2 ? (
        <div className="flex h-40 items-center justify-center text-sm text-slate-400">
          Con un solo salto, o sin saltos, todavía no hay línea de tiempo.
        </div>
      ) : plotted.length === 0 ? (
        <div className="flex h-40 items-center justify-center text-sm text-slate-400">
          No hay puntos para esta vista. Elegí otro índice o registrá los saltos que le faltan.
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={280}>
          <LineChart data={plotted} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
            <XAxis
              dataKey="date"
              tickFormatter={formatChartDate}
              tick={{ fontSize: 11, fill: "#94a3b8" }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} axisLine={false} tickLine={false} width={40} />
            <Tooltip content={<JumpChartTooltip unit={unit} />} />
            {view === "heights" ? <Legend wrapperStyle={{ fontSize: 12 }} /> : null}
            {view === "heights" ? (
              HEIGHT_LINES.map((line) => (
                <Line
                  key={line.key}
                  type="monotone"
                  dataKey={line.key}
                  name={line.name}
                  stroke={line.stroke}
                  strokeWidth={2.5}
                  connectNulls={false}
                  dot={{ r: 3, fill: line.stroke, strokeWidth: 0 }}
                  activeDot={{ r: 5, fill: line.stroke, strokeWidth: 2, stroke: "#fff" }}
                />
              ))
            ) : (
              <Line
                type="monotone"
                dataKey={indexKey}
                name={indexLabel}
                stroke="#6366f1"
                strokeWidth={2.5}
                connectNulls={false}
                dot={{ r: 3, fill: "#6366f1", strokeWidth: 0 }}
                activeDot={{ r: 5, fill: "#6366f1", strokeWidth: 2, stroke: "#fff" }}
              />
            )}
          </LineChart>
        </ResponsiveContainer>
      )}
    </section>
  );
}
