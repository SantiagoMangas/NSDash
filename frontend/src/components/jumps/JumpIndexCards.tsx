"use client";

import { useCallback, useEffect, useState } from "react";
import { LoadingCard } from "@/components/ui/LoadingCard";
import { getJumpIndices, type JumpIndex, type JumpIndices, type JumpLog } from "@/lib/api/jumps";
import { parseApiError } from "@/lib/utils";

/** Mismas clases que `sessionSummaryPrimitives` (HIIT Largo / MAS Training). */
const summaryCellCls = "bg-white px-3 py-3 space-y-2.5";

const BADGE = {
  emerald: "bg-emerald-100 text-emerald-800",
  blue: "bg-blue-100 text-blue-800",
  amber: "bg-amber-100 text-amber-900",
  orange: "bg-orange-100 text-orange-800",
  slate: "bg-slate-100 text-slate-700",
} as const;

const ROW = {
  emerald: "bg-green-50",
  blue: "bg-blue-50",
  amber: "bg-yellow-100",
  orange: "bg-orange-50",
  slate: "bg-slate-50",
} as const;

type Tone = keyof typeof BADGE;

function categoryTone(category: string | null): Tone {
  if (!category) return "slate";
  const text = category.toLowerCase();
  if (text.startsWith("excelente")) return "emerald";
  if (text.startsWith("déficit") || text.startsWith("deficit")) return "orange";
  if (text.includes("buena")) return "blue";
  if (text.includes("normal")) return "amber";
  return "slate";
}

function shortBadgeLabel(category: string | null): string | null {
  if (!category) return null;
  const text = category.toLowerCase();
  if (text.startsWith("excelente")) return "Excelente";
  if (text.startsWith("déficit") || text.startsWith("deficit")) return "Déficit";
  if (text.includes("buena")) return "Buena";
  if (text.includes("normal")) return "Normal";
  return null;
}

function formatPercent(value: number | null | undefined): string {
  if (typeof value !== "number" || Number.isNaN(value)) return "—";
  return value.toLocaleString("es-AR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
}

function formatIndex(value: number): string {
  return value.toLocaleString("es-AR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatCm(value: number): string {
  return value.toLocaleString("es-AR", { maximumFractionDigits: 1 });
}

function formatMs(value: number): string {
  return value.toLocaleString("es-AR", { maximumFractionDigits: 0 });
}

function missingText(index: JumpIndex | null | undefined): string {
  const missing = index && Array.isArray(index.missing) ? index.missing : [];
  const items = missing.length > 0 ? missing : ["dato"];
  return `Falta registrar: ${items.join(", ")}`;
}

function JumpIndexCard({
  title,
  titleAside,
  badgeShort,
  badgeFull,
  badgeTone,
  columns,
  values,
  rowTone,
  note,
  missing,
  missingMessage,
}: {
  title: string;
  /** Texto secundario junto al título (p. ej. cajón del DJ). */
  titleAside?: string;
  badgeShort?: string | null;
  badgeFull?: string | null;
  badgeTone: Tone;
  columns: string[];
  values: string[];
  rowTone: Tone;
  note?: string | null;
  missing?: boolean;
  missingMessage?: string;
}) {
  const titleBlock = (
    <span className="inline-flex min-w-0 items-baseline gap-x-1.5">
      <span className="text-xs font-semibold text-slate-900">{title}</span>
      {titleAside ? (
        <span className="whitespace-nowrap text-[10px] font-normal leading-tight text-slate-400">
          {titleAside}
        </span>
      ) : null}
    </span>
  );

  const cardHeader = (
    <div
      className={`${summaryCellCls} flex items-center justify-between gap-2 border-b border-slate-200 !space-y-0`}
    >
      <div className="min-w-0">{titleBlock}</div>
      {badgeShort && !missing ? (
        <span
          title={badgeFull ?? undefined}
          className={`shrink-0 whitespace-nowrap rounded-full px-2 py-0.5 text-[10px] font-semibold leading-tight ${BADGE[badgeTone]}`}
        >
          {badgeShort}
        </span>
      ) : null}
    </div>
  );

  if (missing) {
    return (
      <div className="overflow-hidden rounded-xl border border-indigo-100 bg-white shadow-sm">
        {cardHeader}
        <div className={`${summaryCellCls} text-sm text-slate-500 !space-y-0`}>{missingMessage}</div>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-indigo-100 bg-white shadow-sm">
      {cardHeader}

      <div className="border-t border-slate-200">
        <table className="w-full table-fixed text-left text-xs text-slate-700">
          <colgroup>
            <col className="w-1/3" />
            <col className="w-1/3" />
            <col className="w-1/3" />
          </colgroup>
          <thead className="bg-slate-100 text-slate-600">
            <tr>
              {columns.map((header) => (
                <th key={header} className="px-3 py-2 font-semibold">
                  {header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr className={ROW[rowTone]}>
              {values.map((cell, index) => (
                <td key={index} className="px-3 py-2.5 font-medium tabular-nums text-slate-900">
                  {cell}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>

      {note ? (
        <div className={`${summaryCellCls} border-t border-slate-200 text-xs text-slate-500 !space-y-0`}>
          {note}
        </div>
      ) : null}
    </div>
  );
}

export function JumpIndexCards({ athleteId, refreshKey }: { athleteId: number; refreshKey: number }) {
  const [indices, setIndices] = useState<JumpIndices | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setIndices(await getJumpIndices(athleteId));
    } catch (err: unknown) {
      setIndices(null);
      setError(parseApiError(err, "No se pudieron cargar los índices."));
    } finally {
      setLoading(false);
    }
  }, [athleteId]);

  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  if (loading && !indices) return <LoadingCard message="Cargando índices..." />;

  const sj = indices?.sj?.height_cm;
  const cmj = indices?.cmj?.height_cm;
  const abk = indices?.abk?.height_cm;
  const dj = indices?.dj;

  const ieReady = typeof indices?.ie?.value === "number";
  const icReady = typeof indices?.ic?.value === "number";
  const rsiReady = typeof indices?.rsi?.value === "number" && dj != null;
  const driReady = typeof indices?.dri?.value === "number" && dj != null;

  const boxAside =
    dj?.box_height_cm != null ? `Cajón ${formatCm(dj.box_height_cm)} cm` : undefined;

  return (
    <section className="rounded-2xl border border-slate-100 bg-white p-6 shadow-sm">
      <h2 className="mb-1 text-base font-semibold text-slate-700">Índices</h2>
      <p className="mb-4 text-xs text-slate-400">Calculados con el último salto de cada tipo.</p>
      {error ? <p className="mb-3 text-sm text-red-600">{error}</p> : null}
      {indices ? (
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          <JumpIndexCard
            title="Índice elástico"
            badgeShort={shortBadgeLabel(indices.ie.category)}
            badgeFull={indices.ie.category}
            badgeTone={categoryTone(indices.ie.category)}
            missing={!ieReady}
            missingMessage={missingText(indices.ie)}
            columns={["Índice (%)", "SJ (cm)", "CMJ (cm)"]}
            values={[
              formatPercent(indices.ie?.value),
              sj != null ? formatCm(sj) : "—",
              cmj != null ? formatCm(cmj) : "—",
            ]}
            rowTone={categoryTone(indices.ie.category)}
            note={
              indices.ie.low_margin ? "CMJ − SJ < 4 cm: leer siempre junto a la altura" : null
            }
          />
          <JumpIndexCard
            title="Coordinación"
            badgeShort={shortBadgeLabel(indices.ic.category)}
            badgeFull={indices.ic.category}
            badgeTone={categoryTone(indices.ic.category)}
            missing={!icReady}
            missingMessage={missingText(indices.ic)}
            columns={["Índice (%)", "CMJ (cm)", "ABK (cm)"]}
            values={[
              formatPercent(indices.ic?.value),
              cmj != null ? formatCm(cmj) : "—",
              abk != null ? formatCm(abk) : "—",
            ]}
            rowTone={categoryTone(indices.ic.category)}
          />
          <JumpIndexCard
            title="RSI"
            titleAside={boxAside}
            badgeShort="Reactividad"
            badgeFull="Reactividad"
            badgeTone="slate"
            missing={!rsiReady}
            missingMessage={missingText(indices.rsi)}
            columns={["RSI", "Cont. (ms)", "Alt. (cm)"]}
            values={reactivityCells(indices.rsi.value, dj)}
            rowTone="slate"
          />
          <JumpIndexCard
            title="DRI"
            titleAside={boxAside}
            badgeShort="Reactividad"
            badgeFull="Reactividad"
            badgeTone="slate"
            missing={!driReady}
            missingMessage={missingText(indices.dri)}
            columns={["DRI", "Cont. (ms)", "Alt. (cm)"]}
            values={reactivityCells(indices.dri.value, dj)}
            rowTone="slate"
          />
        </div>
      ) : null}
    </section>
  );
}

function reactivityCells(value: number | null, log: JumpLog | null | undefined): string[] {
  if (value === null || !log || log.contact_time_ms === null) {
    return ["—", "—", "—"];
  }
  return [formatIndex(value), formatMs(log.contact_time_ms), formatCm(log.height_cm)];
}