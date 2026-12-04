import type { ReactNode } from "react";
import type {
  HiitContinuoCalculateResponse,
  HiitCortoCalculateResponse,
  HiitLargoCalculateResponse,
  RsaCalculateResponse,
} from "@/lib/api/sessions";
import {
  HeaderCell,
  SavedTopColumns,
  SummaryCardShell,
  SummaryField,
  SummaryRitmoField,
  SummaryVelocityField,
  formatSummaryMeters,
  pausaLine,
  ratioWithMacroContent,
  sessionVolumeFooterLine,
  trabajoLine,
} from "./sessionSummaryPrimitives";
import { distanciaResultLabels } from "./trainingSessionLabels";

function num(request: Record<string, unknown>, key: string): number {
  const v = request[key];
  return typeof v === "number" ? v : Number(v);
}

function topAlignedIntensity(
  min: Parameters<typeof pausaLine>[0],
  max: Parameters<typeof pausaLine>[1],
  middle: ReactNode,
  ratio: ReactNode,
) {
  return (
    <SavedTopColumns
      columns={[
        <>
          <SummaryField label="Tiempo de trabajo">{trabajoLine(min, max)}</SummaryField>
          <SummaryVelocityField min={min} max={max} />
        </>,
        <>
          {middle}
          <SummaryRitmoField min={min} max={max} />
        </>,
        <>
          {ratio}
          <SummaryField label="Tiempo de pausa">{pausaLine(min, max)}</SummaryField>
        </>,
      ]}
    />
  );
}

export function HiitCortoSessionSummaryCard({
  result: r,
  request,
  showSavedBanner = true,
}: {
  result: HiitCortoCalculateResponse;
  request: Record<string, unknown>;
  showSavedBanner?: boolean;
}) {
  const ratio = typeof request.ratio === "string" ? request.ratio : "—";
  const distancia = num(request, "distancia_m");
  const macro = num(request, "macro_pausa_min");
  const reps = num(request, "reps");

  return (
    <SummaryCardShell
      showSavedBanner={showSavedBanner}
      header={
        <>
          <HeaderCell className="!text-left font-semibold">HIIT Corto</HeaderCell>
          <HeaderCell>{formatSummaryMeters(distancia)}</HeaderCell>
          <HeaderCell>
            <span className="text-slate-400" aria-hidden="true">
              —
            </span>
          </HeaderCell>
          <HeaderCell>
            <span className="text-slate-400"> </span>
          </HeaderCell>
        </>
      }
      body={topAlignedIntensity(
        r.min,
        r.max,
        null,
        <SummaryField label="Ratio">{ratioWithMacroContent(ratio, macro)}</SummaryField>,
      )}
      footer={sessionVolumeFooterLine({
        volumenSerieM: distancia * reps,
        volumenTrabajoM: r.volumen_m,
      })}
    />
  );
}

export function HiitLargoSessionSummaryCard({
  result: r,
  request,
  showSavedBanner = true,
}: {
  result: HiitLargoCalculateResponse;
  request: Record<string, unknown>;
  showSavedBanner?: boolean;
}) {
  const ratio = typeof request.ratio === "string" ? request.ratio : "—";
  const distancia = num(request, "distancia_m");
  const macro = num(request, "macro_pausa_min");
  const reps = num(request, "reps");

  return (
    <SummaryCardShell
      showSavedBanner={showSavedBanner}
      header={
        <>
          <HeaderCell className="!text-left font-semibold">HIIT Largo</HeaderCell>
          <HeaderCell>{formatSummaryMeters(distancia)}</HeaderCell>
          <HeaderCell>
            <span className="text-slate-400" aria-hidden="true">
              —
            </span>
          </HeaderCell>
          <HeaderCell>
            <span className="text-slate-400"> </span>
          </HeaderCell>
        </>
      }
      body={topAlignedIntensity(
        r.min,
        r.max,
        null,
        <SummaryField label="Ratio">{ratioWithMacroContent(ratio, macro)}</SummaryField>,
      )}
      footer={sessionVolumeFooterLine({
        volumenSerieM: distancia * reps,
        volumenTrabajoM: r.volumen_m,
      })}
    />
  );
}

export function HiitContinuoSessionSummaryCard({
  result: r,
  request,
  showSavedBanner = true,
}: {
  result: HiitContinuoCalculateResponse;
  request: Record<string, unknown>;
  showSavedBanner?: boolean;
}) {
  const ratio = typeof request.ratio === "string" ? request.ratio : "—";
  const macro = num(request, "macro_pausa_min");
  const trabajoLabel =
    request.trabajo_min != null
      ? `${num(request, "trabajo_min")} min trabajo`
      : `${num(request, "trabajo_s")} s trabajo`;

  return (
    <SummaryCardShell
      showSavedBanner={showSavedBanner}
      header={
        <>
          <HeaderCell className="!text-left font-semibold">HIIT Continuo</HeaderCell>
          <HeaderCell>{r.entrenamiento}</HeaderCell>
          <HeaderCell>{trabajoLabel}</HeaderCell>
          <HeaderCell>
            <span className="text-slate-400" aria-hidden="true">
              —
            </span>
          </HeaderCell>
        </>
      }
      body={topAlignedIntensity(
        r.min,
        r.max,
        <>
          <SummaryField label={distanciaResultLabels.hiitContinuo}>
            <p>
              Mín {formatSummaryMeters(r.min.distancia_m)} · Máx {formatSummaryMeters(r.max.distancia_m)}
            </p>
          </SummaryField>
          <SummaryField label="Z2 (pausa activa)">
            <p>
              {r.z2_kmh.toFixed(2)} km/h ({r.z2_ritmo_str}) · {r.z2_pct_min.toFixed(0)}–{r.z2_pct_max.toFixed(0)} % ref.
            </p>
          </SummaryField>
        </>,
        <SummaryField label="Ratio">{ratioWithMacroContent(ratio, macro)}</SummaryField>,
      )}
      footer={sessionVolumeFooterLine({
        volumenSerieM: r.volumen_serie_m,
        volumenTrabajoM: r.volumen_trabajo_m,
      })}
    />
  );
}

export function RsaSessionSummaryCard({
  result: r,
  request,
  showSavedBanner = true,
}: {
  result: RsaCalculateResponse;
  request: Record<string, unknown>;
  showSavedBanner?: boolean;
}) {
  const ratio = typeof request.ratio === "string" ? request.ratio : "—";
  const distancia = num(request, "distancia_m");
  return (
    <SummaryCardShell
      showSavedBanner={showSavedBanner}
      header={
        <>
          <HeaderCell className="!text-left font-semibold">RSA</HeaderCell>
          <HeaderCell>{r.entrenamiento}</HeaderCell>
          <HeaderCell>{formatSummaryMeters(distancia)}</HeaderCell>
          <HeaderCell>
            <span className="text-slate-400" aria-hidden="true">
              —
            </span>
          </HeaderCell>
        </>
      }
      body={topAlignedIntensity(
        r.min,
        r.max,
        null,
        <SummaryField label="Ratio">{ratioWithMacroContent(ratio, 0)}</SummaryField>,
      )}
      footer={sessionVolumeFooterLine({
        volumenSerieM: r.volumen_serie_m,
        volumenTrabajoM: r.volumen_trabajo_m,
      })}
    />
  );
}