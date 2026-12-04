import type { MasTrainingCalculateResponse } from "@/lib/api/sessions";
import {
  HeaderCell,
  SavedAlignedColumns,
  SummaryCardShell,
  SummaryField,
  formatSummaryMeters,
  pausaLine,
  ratioWithMacroContent,
  ritmoLine,
  sessionVolumeFooterLine,
  trabajoLine,
  velocityLine,
} from "./sessionSummaryPrimitives";
import { distanciaResultLabels } from "./trainingSessionLabels";

export type MasTrainingSavedSnapshot = {
  result: MasTrainingCalculateResponse;
  ratio: string;
  request?: Record<string, unknown>;
};

function num(request: Record<string, unknown> | undefined, key: string, fallback: number): number {
  if (!request) return fallback;
  const v = request[key];
  return typeof v === "number" ? v : Number(v) || fallback;
}

type Props = {
  snapshot: MasTrainingSavedSnapshot;
  showSavedBanner?: boolean;
};

export function MasTrainingSessionSummaryCard({ snapshot, showSavedBanner = true }: Props) {
  const { result: r, ratio, request } = snapshot;
  const macro = num(request, "macro_pausa_min", 0);
  return (
    <SummaryCardShell
      showSavedBanner={showSavedBanner}
      header={
        <>
          <HeaderCell className="!text-left font-semibold">MAS Training</HeaderCell>
          <HeaderCell>{r.entrenamiento}</HeaderCell>
          <HeaderCell>COD {r.cod}</HeaderCell>
          <HeaderCell>
            {r.cod === "SI" ? (
              <>
                <span className="block text-[10px] font-semibold uppercase tracking-wide text-slate-500">Shuttles</span>
                <span className="mt-0.5 inline-block">{r.shuttles}</span>
              </>
            ) : (
              <span className="text-slate-400">—</span>
            )}
          </HeaderCell>
        </>
      }
      body={
        <SavedAlignedColumns
          columns={[
            {
              top: <SummaryField label="Tiempo de trabajo">{trabajoLine(r.min, r.max)}</SummaryField>,
              bottom: <SummaryField label="Velocidad">{velocityLine(r.min, r.max)}</SummaryField>,
            },
            {
              top: (
                <SummaryField label={distanciaResultLabels.masTraining}>
                  <p>
                    Mín {formatSummaryMeters(r.min.distancia_m)} · Máx {formatSummaryMeters(r.max.distancia_m)}
                  </p>
                </SummaryField>
              ),
              bottom: <SummaryField label="Ritmo">{ritmoLine(r.min, r.max)}</SummaryField>,
            },
            {
              top: <SummaryField label="Ratio">{ratioWithMacroContent(ratio, macro)}</SummaryField>,
              bottom: <SummaryField label="Tiempo de pausa">{pausaLine(r.min, r.max)}</SummaryField>,
            },
          ]}
        />
      }
      footer={sessionVolumeFooterLine({
        volumenSerieM: r.max.volumen_serie_m,
        volumenTrabajoM: r.max.volumen_trabajo_m,
      })}
    />
  );
}