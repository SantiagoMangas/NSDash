"use client";

import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { LoadingCard } from "@/components/ui/LoadingCard";
import { getJumpTimeline, type JumpTimelinePoint } from "@/lib/api/jumps";
import { formatDisplayDate } from "@/lib/date";
import { parseApiError } from "@/lib/utils";

type View = "heights" | "indices";
type HeightKey = "sj" | "cmj" | "abk";
type IndexKey = "ie" | "ic" | "rsi" | "dri";

const GROUP_MIN_WIDTH = 56;
const CHART_HEIGHT = 248;
const MARGIN = { top: 16, right: 12, bottom: 44, left: 44 };

const HEIGHT_KEYS: HeightKey[] = ["sj", "cmj", "abk"];
const INDEX_KEYS: IndexKey[] = ["ie", "ic", "rsi", "dri"];

const HEIGHT_META: Record<HeightKey, { label: string; color: string; slot: number }> = {
  sj: { label: "SJ", color: "#6366f1", slot: 0 },
  cmj: { label: "CMJ", color: "#0ea5e9", slot: 1 },
  abk: { label: "ABK", color: "#10b981", slot: 2 },
};

const INDEX_META: Record<IndexKey, { label: string; color: string; panel: "porcentajes" | "reactividad"; slot: number }> =
  {
    ie: { label: "IE", color: "#6366f1", panel: "porcentajes", slot: 0 },
    ic: { label: "IC", color: "#0ea5e9", panel: "porcentajes", slot: 1 },
    rsi: { label: "RSI", color: "#10b981", panel: "reactividad", slot: 0 },
    dri: { label: "DRI", color: "#f59e0b", panel: "reactividad", slot: 1 },
  };

type TooltipState = {
  x: number;
  y: number;
  date: string;
  label: string;
  value: number;
  unit: string;
};

function formatBarValue(value: number, decimals: number): string {
  return value.toLocaleString("es-AR", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function formatAxisDate(dateStr: string, groupWidth: number): string {
  if (groupWidth < 72) {
    const full = formatDisplayDate(dateStr);
    const [dd, mm] = full.split("/");
    return `${dd}/${mm}`;
  }
  return formatDisplayDate(dateStr);
}

function niceMax(value: number): number {
  if (!Number.isFinite(value) || value <= 0) return 1;
  const exp = Math.pow(10, Math.floor(Math.log10(value)));
  const norm = value / exp;
  const step = norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 5 ? 5 : 10;
  return step * exp;
}

function useSortedPoints(points: JumpTimelinePoint[]) {
  return useMemo(
    () => [...points].sort((a, b) => a.date.localeCompare(b.date)),
    [points],
  );
}

function toggleSetKey<T extends string>(prev: Set<T>, key: T, allKeys: readonly T[]): Set<T> {
  const next = new Set(prev);
  if (next.has(key)) {
    if (next.size <= 1) return prev;
    next.delete(key);
  } else {
    next.add(key);
  }
  if (next.size === 0) return new Set(allKeys);
  return next;
}

function FilterChips<T extends string>({
  allLabel,
  options,
  selected,
  onSelectAll,
  onToggle,
}: {
  allLabel: string;
  options: Array<{ key: T; label: string; color?: string }>;
  selected: Set<T>;
  onSelectAll: () => void;
  onToggle: (key: T) => void;
}) {
  const allActive = selected.size === options.length;
  return (
    <div className="mb-4 flex flex-wrap gap-2">
      <button
        type="button"
        onClick={onSelectAll}
        className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${
          allActive
            ? "bg-indigo-600 text-white shadow-sm"
            : "bg-slate-100 text-slate-600 hover:bg-slate-200"
        }`}
      >
        {allLabel}
      </button>
      {options.map((opt) => {
        const active = selected.has(opt.key);
        return (
          <button
            key={opt.key}
            type="button"
            onClick={() => onToggle(opt.key)}
            className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
              active ? "border-transparent text-white shadow-sm" : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
            style={active && opt.color ? { backgroundColor: opt.color } : undefined}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}

function getHeightValue(point: JumpTimelinePoint, key: HeightKey): number | null {
  const v = point[key];
  return typeof v === "number" && !Number.isNaN(v) ? v : null;
}

function getIndexValue(point: JumpTimelinePoint, key: IndexKey): number | null {
  const v = point[key];
  return typeof v === "number" && !Number.isNaN(v) ? v : null;
}

function GroupedBarPanel({
  panelId,
  dates,
  pointsByDate,
  keys,
  slotCount,
  slotOf,
  getValue,
  decimals,
  unit,
  valueUnit,
  onTooltip,
  clearTooltip,
}: {
  panelId: "alturas" | "porcentajes" | "reactividad";
  dates: string[];
  pointsByDate: Map<string, JumpTimelinePoint>;
  keys: string[];
  slotCount: number;
  slotOf: (key: string) => number;
  getValue: (point: JumpTimelinePoint, key: string) => number | null;
  decimals: (key: string) => number;
  unit: string;
  valueUnit: (key: string) => string;
  onTooltip: (t: TooltipState) => void;
  clearTooltip: () => void;
}) {
  const innerWidth = Math.max(dates.length * GROUP_MIN_WIDTH, 280);
  const plotWidth = innerWidth - MARGIN.left - MARGIN.right;
  const plotHeight = CHART_HEIGHT - MARGIN.top - MARGIN.bottom;
  const groupWidth = dates.length > 0 ? plotWidth / dates.length : plotWidth;

  const maxVal = useMemo(() => {
    let m = 0;
    for (const d of dates) {
      const p = pointsByDate.get(d);
      if (!p) continue;
      for (const key of keys) {
        const v = getValue(p, key);
        if (v !== null && v > m) m = v;
      }
    }
    return niceMax(m * 1.08);
  }, [dates, keys, pointsByDate, getValue]);

  const yTicks = useMemo(() => {
    const count = 4;
    return Array.from({ length: count + 1 }, (_, i) => (maxVal * i) / count);
  }, [maxVal]);

  const barGap = 4;
  const barsPerGroup = keys.length === 1 ? 1 : slotCount;
  const barWidth = Math.max(4, (groupWidth - barGap * (barsPerGroup + 1)) / barsPerGroup);

  return (
    <div data-panel={panelId} className="min-w-0">
      <svg
        width={innerWidth}
        height={CHART_HEIGHT}
        className="block max-w-none"
        onMouseLeave={clearTooltip}
        role="img"
        aria-label={`Gráfico ${panelId}`}
      >
        {yTicks.map((tick) => {
          const y = MARGIN.top + plotHeight - (tick / maxVal) * plotHeight;
          return (
            <g key={tick}>
              <line
                x1={MARGIN.left}
                x2={innerWidth - MARGIN.right}
                y1={y}
                y2={y}
                stroke="#f1f5f9"
                strokeDasharray="4 4"
              />
              <text x={MARGIN.left - 8} y={y + 4} textAnchor="end" fontSize={10} fill="#94a3b8">
                {unit === "%"
                  ? `${formatBarValue(tick, tick % 1 ? 1 : 0)}%`
                  : unit === "cm"
                    ? `${formatBarValue(tick, tick % 1 ? 1 : 0)}`
                    : formatBarValue(tick, 2)}
              </text>
            </g>
          );
        })}

        {dates.map((date, gi) => {
          const point = pointsByDate.get(date);
          if (!point) return null;
          const gx = MARGIN.left + gi * groupWidth;
          return (
            <g key={date}>
              <text
                x={gx + groupWidth / 2}
                y={CHART_HEIGHT - 10}
                textAnchor="middle"
                fontSize={10}
                fill="#94a3b8"
              >
                {formatAxisDate(date, groupWidth)}
              </text>
              {keys.map((key) => {
                const value = getValue(point, key);
                if (value === null) return null;
                const meta =
                  panelId === "alturas"
                    ? HEIGHT_META[key as HeightKey]
                    : INDEX_META[key as IndexKey];
                const slot = keys.length === 1 ? 0 : slotOf(key);
                const bx = gx + barGap + slot * (barWidth + barGap);
                const bh = (value / maxVal) * plotHeight;
                const by = MARGIN.top + plotHeight - bh;
                const showLabel = barWidth >= 18;
                return (
                  <g key={key}>
                    <rect
                      data-bar={key}
                      data-date={date}
                      x={bx}
                      y={by}
                      width={barWidth}
                      height={Math.max(bh, 1)}
                      fill={meta.color}
                      rx={2}
                      onMouseEnter={(e) => {
                        const rect = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect();
                        onTooltip({
                          x: e.clientX - rect.left,
                          y: e.clientY - rect.top,
                          date,
                          label: meta.label,
                          value,
                          unit: valueUnit(key),
                        });
                      }}
                    />
                    {showLabel ? (
                      <text
                        x={bx + barWidth / 2}
                        y={by - 4}
                        textAnchor="middle"
                        fontSize={9}
                        fill="#475569"
                      >
                        {formatBarValue(value, decimals(key))}
                      </text>
                    ) : null}
                  </g>
                );
              })}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function JumpTimelineChart({ athleteId, refreshKey }: { athleteId: number; refreshKey: number }) {
  const [points, setPoints] = useState<JumpTimelinePoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<View>("heights");
  const [heightKeys, setHeightKeys] = useState<Set<HeightKey>>(() => new Set(HEIGHT_KEYS));
  const [indexKeys, setIndexKeys] = useState<Set<IndexKey>>(() => new Set(INDEX_KEYS));
  const [tooltip, setTooltip] = useState<TooltipState | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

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

  const sorted = useSortedPoints(points);

  const pointsByDate = useMemo(() => {
    const map = new Map<string, JumpTimelinePoint>();
    for (const p of sorted) map.set(p.date, p);
    return map;
  }, [sorted]);

  const heightDates = useMemo(() => {
    return sorted
      .filter((p) => HEIGHT_KEYS.some((k) => getHeightValue(p, k) !== null))
      .map((p) => p.date);
  }, [sorted]);

  const indexDates = useMemo(() => sorted.map((p) => p.date), [sorted]);

  const activeHeightKeys = useMemo(
    () => HEIGHT_KEYS.filter((k) => heightKeys.has(k)),
    [heightKeys],
  );

  const percentKeys = useMemo(
    () => (["ie", "ic"] as const).filter((k) => indexKeys.has(k)),
    [indexKeys],
  );
  const reactKeys = useMemo(
    () => (["rsi", "dri"] as const).filter((k) => indexKeys.has(k)),
    [indexKeys],
  );

  const hasHeightData = heightDates.length > 0;
  const hasIndexData = useMemo(
    () =>
      sorted.some((p) =>
        INDEX_KEYS.some((k) => getIndexValue(p, k) !== null),
      ),
    [sorted],
  );

  useLayoutEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    el.scrollLeft = el.scrollWidth - el.clientWidth;
  }, [view, heightDates.length, indexDates.length, heightKeys, indexKeys]);

  const legendHeights = HEIGHT_KEYS.filter((k) => heightKeys.has(k));

  return (
    <section className="max-w-full overflow-hidden rounded-2xl border border-slate-100 bg-white p-6 shadow-sm">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-base font-semibold text-slate-700">Línea de tiempo</h2>
          <p className="mt-1 text-xs text-slate-500">
            Comparación por fecha: cada grupo de barras es una evaluación.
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

      {view === "heights" ? (
        <>
          <FilterChips
            allLabel="Todos"
            options={HEIGHT_KEYS.map((k) => ({ key: k, label: HEIGHT_META[k].label, color: HEIGHT_META[k].color }))}
            selected={heightKeys}
            onSelectAll={() => setHeightKeys(new Set(HEIGHT_KEYS))}
            onToggle={(k) => setHeightKeys((prev) => toggleSetKey(prev, k, HEIGHT_KEYS))}
          />
          <ChartLegend items={legendHeights.map((k) => ({ label: HEIGHT_META[k].label, color: HEIGHT_META[k].color }))} />
        </>
      ) : (
        <>
          <FilterChips
            allLabel="Todos"
            options={INDEX_KEYS.map((k) => ({ key: k, label: INDEX_META[k].label, color: INDEX_META[k].color }))}
            selected={indexKeys}
            onSelectAll={() => setIndexKeys(new Set(INDEX_KEYS))}
            onToggle={(k) => setIndexKeys((prev) => toggleSetKey(prev, k, INDEX_KEYS))}
          />
        </>
      )}

      {loading ? (
        <LoadingCard message="Cargando gráfico..." />
      ) : error ? (
        <div className="flex h-40 items-center justify-center text-sm text-red-600">{error}</div>
      ) : view === "heights" && !hasHeightData ? (
        <div className="flex h-40 items-center justify-center text-sm text-slate-400">
          Todavía no hay alturas de salto para comparar. Registrá SJ, CMJ o ABK en distintas fechas.
        </div>
      ) : view === "indices" && !hasIndexData ? (
        <div className="flex h-40 items-center justify-center text-sm text-slate-400">
          No hay índices calculables en el historial. Completá los saltos necesarios para cada fecha.
        </div>
      ) : (
        <div className="relative min-w-0">
          <div ref={scrollRef} className="max-w-full overflow-x-auto overflow-y-hidden overscroll-x-contain">
            {view === "heights" ? (
              <GroupedBarPanel
                panelId="alturas"
                dates={heightDates}
                pointsByDate={pointsByDate}
                keys={activeHeightKeys}
                slotCount={3}
                slotOf={(key) => HEIGHT_META[key as HeightKey].slot}
                getValue={(p, key) => getHeightValue(p, key as HeightKey)}
                decimals={() => 1}
                unit="cm"
                valueUnit={() => "cm"}
                onTooltip={setTooltip}
                clearTooltip={() => setTooltip(null)}
              />
            ) : (
              <div className="flex flex-col gap-6">
                {percentKeys.length > 0 ? (
                  <GroupedBarPanel
                    panelId="porcentajes"
                    dates={indexDates}
                    pointsByDate={pointsByDate}
                    keys={[...percentKeys]}
                    slotCount={2}
                    slotOf={(key) => INDEX_META[key as IndexKey].slot}
                    getValue={(p, key) => getIndexValue(p, key as IndexKey)}
                    decimals={() => 1}
                    unit="%"
                    valueUnit={() => "%"}
                    onTooltip={setTooltip}
                    clearTooltip={() => setTooltip(null)}
                  />
                ) : null}
                {reactKeys.length > 0 ? (
                  <GroupedBarPanel
                    panelId="reactividad"
                    dates={indexDates}
                    pointsByDate={pointsByDate}
                    keys={[...reactKeys]}
                    slotCount={2}
                    slotOf={(key) => INDEX_META[key as IndexKey].slot}
                    getValue={(p, key) => getIndexValue(p, key as IndexKey)}
                    decimals={() => 2}
                    unit=""
                    valueUnit={() => ""}
                    onTooltip={setTooltip}
                    clearTooltip={() => setTooltip(null)}
                  />
                ) : null}
              </div>
            )}
          </div>
          {tooltip ? (
            <div
              className="pointer-events-none absolute z-10 rounded-2xl border border-indigo-100 bg-white/95 px-3 py-2 text-sm shadow-lg"
              style={{ left: Math.min(tooltip.x + 12, 280), top: Math.max(tooltip.y - 48, 8) }}
            >
              <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                {formatDisplayDate(tooltip.date)}
              </p>
              <p className="font-semibold text-slate-800">
                {tooltip.label}: {formatBarValue(tooltip.value, tooltip.unit === "%" ? 1 : tooltip.label === "IE" || tooltip.label === "IC" ? 1 : 2)}
                {tooltip.unit ? ` ${tooltip.unit}` : ""}
              </p>
            </div>
          ) : null}
        </div>
      )}
    </section>
  );
}

function ChartLegend({ items }: { items: Array<{ label: string; color: string }> }) {
  if (items.length === 0) return null;
  return (
    <div className="mb-2 flex flex-wrap gap-4 text-xs text-slate-600">
      {items.map((item) => (
        <span key={item.label} className="inline-flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: item.color }} />
          {item.label}
        </span>
      ))}
    </div>
  );
}