import type { TempoRunCalculateResponse } from "@/lib/api/sessions";
import {
  SavedAlignedColumns,
  SummaryField,
  formatSummaryMeters,
  ritmoLine,
  sessionVolumeFooterLine,
  velocityLine,
} from "./sessionSummaryPrimitives";

export type TempoRunSavedSnapshot = {
  result: TempoRunCalculateResponse;
  ratio: string;
};

type Props = {
  snapshot: TempoRunSavedSnapshot;
  /** Si es false, no muestra la franja «Sesión guardada…» (p. ej. historial). */
  showSavedBanner?: boolean;
};

export function TempoRunSessionSummaryCard({ snapshot, showSavedBanner = true }: Props) {
  const { result: r, ratio } = snapshot;
  const cellCls = "bg-white px-3 py-3 space-y-2.5";

  return (
    <div className="overflow-hidden rounded-xl border border-indigo-100 bg-white shadow-sm">
      {showSavedBanner ? (
        <div className="border-b border-indigo-100 bg-indigo-50 px-3 py-2">
          <p className="text-xs font-semibold text-indigo-900">Sesión guardada en el atleta</p>
        </div>
      ) : null}
      <div className="grid grid-cols-2 gap-px bg-slate-200 border-b border-slate-200 sm:grid-cols-4">
        <div className={`${cellCls} text-xs font-semibold text-slate-800 !space-y-0`}>Tempo Run</div>
        <div className={`${cellCls} text-center text-xs font-medium text-slate-800 !space-y-0`}>{r.entrenamiento}</div>
        <div className={`${cellCls} text-center text-xs font-medium text-slate-800 !space-y-0`}>COD {r.cod}</div>
        <div className={`${cellCls} text-center text-xs font-medium text-slate-800 !space-y-0`}>
          {r.cod === "SI" ? (
            <>
              <span className="block text-[10px] font-semibold uppercase tracking-wide text-slate-500">Shuttles</span>
              <span className="mt-0.5 inline-block">{r.shuttles}</span>
            </>
          ) : (
            <span className="text-slate-400">—</span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-px bg-slate-200 sm:grid-cols-3">
        <SavedAlignedColumns
          columns={[
            {
              top: (
                <div>
                  <p className="text-xs text-slate-800">
                    <span className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">Serie</span>{" "}
                    <span className="text-sm font-medium text-slate-900">{formatSummaryMeters(r.distancia_m)}</span>
                  </p>
                  <p className="mt-1 text-xs text-slate-700">
                    Tiempo Mín {r.min.trabajo_str}
                    <span className="text-slate-500"> ({r.min.trabajo_s.toFixed(2)} s)</span>
                    {" · "}
                    Máx {r.max.trabajo_str}
                    <span className="text-slate-500"> ({r.max.trabajo_s.toFixed(2)} s)</span>
                  </p>
                </div>
              ),
              bottom: <SummaryField label="Velocidad">{velocityLine(r.min, r.max)}</SummaryField>,
            },
            {
              top: (
                <SummaryField label="Dis. ajustada">
                  <p className="flex flex-wrap items-baseline gap-x-2 text-sm font-medium text-slate-900">
                    <span>{formatSummaryMeters(r.distancia_ajustada_m)}</span>
                    {r.cod === "SI" ? (
                      <span className="text-[10px] font-normal text-slate-500">
                        ({formatSummaryMeters(r.distancia_m)} ÷ ({r.shuttles} + 1))
                      </span>
                    ) : null}
                  </p>
                </SummaryField>
              ),
              bottom: <SummaryField label="Ritmo">{ritmoLine(r.min, r.max)}</SummaryField>,
            },
            {
              top: (
                <div className="space-y-1 text-xs text-slate-800">
                  <p>
                    <span className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">Ratio</span>{" "}
                    <span className="text-sm font-medium text-slate-900">{ratio.trim()}</span>
                  </p>
                  <p>
                    <span className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">Pausa</span>{" "}
                    {formatSummaryMeters(r.pausa_m)}
                  </p>
                </div>
              ),
              bottom: (
                <SummaryField label="Tiempo de pausa">
                  <p>
                    Mín {r.min.pausa_str}
                    <span className="text-slate-500"> ({r.min.pausa_s.toFixed(2)} s)</span>
                    {" · "}
                    Máx {r.max.pausa_str}
                    <span className="text-slate-500"> ({r.max.pausa_s.toFixed(2)} s)</span>
                  </p>
                </SummaryField>
              ),
            },
          ]}
        />
      </div>

      <div className={`${cellCls} border-t border-slate-200 text-center text-xs font-medium text-slate-800 !space-y-0`}>
        {sessionVolumeFooterLine({
          volumenSerieM: r.volumen_serie_m,
          volumenTrabajoM: r.volumen_trabajo_m,
        })}
      </div>
    </div>
  );
}