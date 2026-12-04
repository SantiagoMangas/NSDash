import type { ReactNode } from "react";

export function formatSummaryMeters(meters: number): string {
  const rounded = Math.round(meters * 100) / 100;
  const value = Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(2);
  return `${value} m`;
}

export function formatDurationMmSs(seconds: number): string {
  const total = Math.round(seconds);
  const minutes = Math.floor(total / 60);
  const secs = total % 60;
  return `${minutes}:${secs.toString().padStart(2, "0")}`;
}

/** Pie de tarjeta / resumen: Volumen serie · Volumen trabajo (sin repetir reps/series/bloques del encabezado). */
export function sessionVolumeFooterLine(options: {
  structure?: string;
  volumenSerieM?: number;
  volumenTrabajoM: number;
}): ReactNode {
  const parts: ReactNode[] = [];
  if (options.structure) {
    parts.push(options.structure);
  }
  if (options.volumenSerieM != null && Number.isFinite(options.volumenSerieM)) {
    parts.push(<>Volumen serie {formatSummaryMeters(options.volumenSerieM)}</>);
  }
  parts.push(<>Volumen trabajo {formatSummaryMeters(options.volumenTrabajoM)}</>);
  return (
    <>
      {parts.map((part, index) => (
        <span key={index}>
          {index > 0 ? " · " : null}
          {part}
        </span>
      ))}
    </>
  );
}

export function InlineSessionVolumeFooter({ children }: { children: ReactNode }) {
  return <p className="text-center text-xs font-medium text-slate-800">{children}</p>;
}

export function SummaryField({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <div className="mt-0.5 text-xs text-slate-800">{children}</div>
    </div>
  );
}

export const summaryCellCls = "bg-white px-3 py-3 space-y-2.5";
export const summaryColCls = "min-w-0 bg-white px-3 py-3 space-y-2.5";

/** Tres columnas apiladas desde arriba (ritmo no se baja a la fila de velocidad). */
export function SavedTopColumns({
  columns,
}: {
  columns: ReactNode[];
}) {
  return (
    <>
      {columns.map((column, index) => (
        <div key={index} className={summaryColCls}>
          {column}
        </div>
      ))}
    </>
  );
}

/** Tres columnas como MAS: el bloque de abajo queda en la misma línea. */
export function SavedAlignedColumns({
  columns,
}: {
  columns: { top: ReactNode; bottom: ReactNode }[];
}) {
  return (
    <>
      {columns.map((column, index) => (
        <div key={index} className="flex min-w-0 flex-col bg-white px-3 py-3">
          <div className="flex-1 space-y-2.5">{column.top}</div>
          <div className="mt-2.5">{column.bottom}</div>
        </div>
      ))}
    </>
  );
}

export function SavedSessionBanner({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <div className="border-b border-indigo-100 bg-indigo-50 px-3 py-2">
      <p className="text-xs font-semibold text-indigo-900">Sesión guardada en el atleta</p>
    </div>
  );
}

export function SummaryCardShell({
  showSavedBanner = true,
  header,
  body,
  footer,
}: {
  showSavedBanner?: boolean;
  header: ReactNode;
  body: ReactNode;
  footer: ReactNode;
}) {
  return (
    <div className="overflow-hidden rounded-xl border border-indigo-100 bg-white shadow-sm">
      <SavedSessionBanner show={showSavedBanner} />
      <div className="grid grid-cols-2 gap-px border-b border-slate-200 bg-slate-200 sm:grid-cols-4">{header}</div>
      <div className="grid grid-cols-1 gap-px bg-slate-200 sm:grid-cols-3">{body}</div>
      <div className={`${summaryCellCls} border-t border-slate-200 text-center text-xs font-medium text-slate-800 !space-y-0`}>
        {footer}
      </div>
    </div>
  );
}

export function HeaderCell({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`${summaryCellCls} text-center text-xs font-medium text-slate-800 !space-y-0 ${className}`}>
      {children}
    </div>
  );
}

type MinMaxIntensity = {
  velocidad_kmh: number;
  ritmo_str: string;
  trabajo_s?: number;
  trabajo_str?: string;
  pausa_s?: number;
  pausa_str?: string;
};

export function trabajoLine(min: MinMaxIntensity, max: MinMaxIntensity) {
  const minLabel = min.trabajo_str ?? formatDurationMmSs(min.trabajo_s ?? 0);
  const maxLabel = max.trabajo_str ?? formatDurationMmSs(max.trabajo_s ?? 0);
  return (
    <p>
      Mín {minLabel}
      {min.trabajo_s != null ? <span className="text-slate-500"> ({min.trabajo_s.toFixed(2)} s)</span> : null}
      {" · "}
      Máx {maxLabel}
      {max.trabajo_s != null ? <span className="text-slate-500"> ({max.trabajo_s.toFixed(2)} s)</span> : null}
    </p>
  );
}

export function pausaLine(min: MinMaxIntensity, max: MinMaxIntensity) {
  const minLabel = min.pausa_str ?? (min.pausa_s != null ? formatDurationMmSs(min.pausa_s) : "—");
  const maxLabel = max.pausa_str ?? (max.pausa_s != null ? formatDurationMmSs(max.pausa_s) : "—");
  return (
    <p>
      Mín {minLabel}
      {min.pausa_s != null ? <span className="text-slate-500"> ({min.pausa_s.toFixed(2)} s)</span> : null}
      {" · "}
      Máx {maxLabel}
      {max.pausa_s != null ? <span className="text-slate-500"> ({max.pausa_s.toFixed(2)} s)</span> : null}
    </p>
  );
}

export function velocityLine(min: MinMaxIntensity, max: MinMaxIntensity) {
  return (
    <p>
      Mín {min.velocidad_kmh.toFixed(2)} km/h · Máx {max.velocidad_kmh.toFixed(2)} km/h
    </p>
  );
}

export function ritmoLine(min: MinMaxIntensity, max: MinMaxIntensity) {
  return (
    <p>
      Mín {min.ritmo_str} · Máx {max.ritmo_str}
    </p>
  );
}

export function SummaryVelocityField({ min, max }: { min: MinMaxIntensity; max: MinMaxIntensity }) {
  return <SummaryField label="Velocidad">{velocityLine(min, max)}</SummaryField>;
}

export function SummaryRitmoField({ min, max }: { min: MinMaxIntensity; max: MinMaxIntensity }) {
  return <SummaryField label="Ritmo">{ritmoLine(min, max)}</SummaryField>;
}

export function ratioWithMacroContent(ratio: string, macroMin: number) {
  const trimmed = ratio.trim();
  if (macroMin > 0) {
    return (
      <p className="text-sm font-medium text-slate-900">
        {trimmed}
        <span className="font-normal text-slate-600"> · Macro pausa {macroMin} min</span>
      </p>
    );
  }
  return <p className="text-sm font-medium text-slate-900">{trimmed}</p>;
}