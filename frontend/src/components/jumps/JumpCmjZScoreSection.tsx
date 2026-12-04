"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { EmptyStateCard } from "@/components/ui/EmptyStateCard";
import { LoadingCard } from "@/components/ui/LoadingCard";
import {
  getJumpIndices,
  getJumpReference,
  getJumpZScoreByGroup,
  getJumpZScoreTeam,
  type JumpReferenceGroup,
  type JumpZScoreAvailable,
  type JumpZScoreResponse,
} from "@/lib/api/jumps";
import { formatDisplayDate } from "@/lib/date";
import {
  defaultGroupId,
  formatDiffCm,
  formatZ,
  normalBellPoints,
  nivelRowKey,
  teamReasonMessage,
  triangleLeftPercent,
  Z_AXIS_TICKS,
  Z_MAX,
  Z_MIN,
  ZSCORE_CHART_HEIGHT,
  ZSCORE_CHART_WIDTH,
  ZSCORE_PAD_X,
  ZSCORE_PAD_Y,
  zScorePadRatio,
  zToSvgX,
} from "@/lib/jumps/zScoreVisual";
import type { Athlete } from "@/lib/types";
import { parseApiError } from "@/lib/utils";

type Props = {
  athleteId: number;
  athlete: Athlete | null;
  refreshKey: number;
};

type CompareValue = string;

const COMPARISON_ROWS: Array<{
  key: string;
  label: string;
  zs: number[];
  gt?: boolean;
  lt?: boolean;
}> = [
  { key: "outlier", label: "Outlier", zs: [3], gt: true },
  { key: "optimo", label: "Óptimo", zs: [2, 1] },
  { key: "media", label: "Media", zs: [0] },
  { key: "bajo", label: "Bajo", zs: [-1, -2] },
  { key: "deficiente", label: "Deficiente", zs: [-3], lt: true },
];

function cutCm(cortes: { z: number; cm: number }[], z: number): number | null {
  const row = cortes.find((item) => item.z === z);
  return row ? row.cm : null;
}

function formatCm(value: number): string {
  return value.toLocaleString("es-AR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
}

function ZScoreBellAndBar({ zGrafico, zReal }: { zGrafico: number; zReal: number }) {
  const width = ZSCORE_CHART_WIDTH;
  const height = ZSCORE_CHART_HEIGHT;
  const padX = ZSCORE_PAD_X;
  const padY = ZSCORE_PAD_Y;
  const padRatio = zScorePadRatio();
  const points = normalBellPoints();
  const maxY = Math.max(...points.map((p) => p.y));
  const path = points
    .map((p, index) => {
      const x = zToSvgX(p.z, width, padX);
      const y = height - padY - (p.y / maxY) * (height - padY * 2);
      return `${index === 0 ? "M" : "L"} ${x} ${y}`;
    })
    .join(" ");
  const markerX = zToSvgX(zGrafico, width, padX);
  const zClamped = Math.min(Z_MAX, Math.max(Z_MIN, zGrafico));
  const markerY =
    height -
    padY -
    (Math.exp(-0.5 * zClamped * zClamped) / maxY) * (height - padY * 2);
  const axisY = height - padY + 16;
  const barLeft = triangleLeftPercent(zGrafico);
  const outOfRange = Math.abs(zReal) > 4;

  return (
    <div className="w-full space-y-2">
      <svg
        viewBox={`0 0 ${width} ${height + 28}`}
        className="block h-[260px] w-full"
        preserveAspectRatio="none"
        role="img"
        aria-label="Campana de z-score"
      >
        <defs>
          <linearGradient id="jump-bell-gradient" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#ef4444" />
            <stop offset="50%" stopColor="#facc15" />
            <stop offset="100%" stopColor="#10b981" />
          </linearGradient>
        </defs>
        <path
          d={path}
          fill="url(#jump-bell-gradient)"
          fillOpacity={0.35}
          stroke="url(#jump-bell-gradient)"
          strokeWidth={2}
        />
        <line
          x1={markerX}
          y1={padY}
          x2={markerX}
          y2={height - padY}
          stroke="#4f46e5"
          strokeWidth={2}
          strokeDasharray="4 3"
        />
        <circle cx={markerX} cy={markerY} r={5} fill="#4f46e5" stroke="#fff" strokeWidth={2} />
        {Z_AXIS_TICKS.map((tick) => {
          const x = zToSvgX(tick, width, padX);
          return (
            <g key={tick}>
              <line x1={x} y1={height - padY} x2={x} y2={height - padY + 6} stroke="#94a3b8" strokeWidth={1} />
              <text x={x} y={axisY} textAnchor="middle" fontSize={11} fill="#64748b">
                {tick}
              </text>
            </g>
          );
        })}
      </svg>

      <div
        className="w-full"
        style={{ paddingLeft: `${padRatio * 100}%`, paddingRight: `${padRatio * 100}%` }}
      >
        <div className="relative h-4 rounded-full bg-gradient-to-r from-red-500 via-amber-400 to-emerald-500 shadow-inner">
          {Z_AXIS_TICKS.map((tick) => (
            <span
              key={tick}
              className="absolute top-0 bottom-0 w-px bg-white/35"
              style={{ left: `${triangleLeftPercent(tick)}%` }}
            />
          ))}
          <span
            className="absolute -top-2 text-[10px] leading-none text-slate-700"
            style={{ left: `${barLeft}%`, transform: "translateX(-50%)" }}
            aria-hidden
          >
            ▼
          </span>
        </div>
        <div className="relative mt-1 h-4 text-[9px] text-slate-400">
          {Z_AXIS_TICKS.map((tick) => (
            <span
              key={tick}
              className="absolute -translate-x-1/2"
              style={{ left: `${triangleLeftPercent(tick)}%` }}
            >
              {tick}
            </span>
          ))}
        </div>
        <p className="mt-1 text-sm text-slate-700">
          z = <span className="font-semibold">{formatZ(zReal)}</span>
          {outOfRange ? (
            <span className="text-xs text-slate-500"> (marcador en el borde; |z| &gt; 4)</span>
          ) : null}
        </p>
      </div>
    </div>
  );
}

export function JumpCmjZScoreSection({ athleteId, athlete, refreshKey }: Props) {
  const sex = athlete?.sex ?? null;
  const teamId = athlete?.team_id ?? null;
  const [compare, setCompare] = useState<CompareValue>("");
  const [references, setReferences] = useState<JumpReferenceGroup[]>([]);
  const [cmjCm, setCmjCm] = useState<number | null>(null);
  const [cmjDate, setCmjDate] = useState<string | null>(null);
  const [score, setScore] = useState<JumpZScoreAvailable | null>(null);
  const [teamBlocked, setTeamBlocked] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showAllRefs, setShowAllRefs] = useState(false);

  const isTeam = compare === "team";

  useEffect(() => {
    let cancelled = false;
    getJumpIndices(athleteId)
      .then((indices) => {
        if (cancelled) return;
        if (indices.cmj) {
          setCmjCm(indices.cmj.height_cm);
          setCmjDate(indices.cmj.date);
        } else {
          setCmjCm(null);
          setCmjDate(null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setCmjCm(null);
          setCmjDate(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [athleteId, refreshKey]);

  useEffect(() => {
    if (sex !== "F" && sex !== "M") {
      setReferences([]);
      return;
    }
    let cancelled = false;
    getJumpReference(sex)
      .then((groups) => {
        if (cancelled) return;
        setReferences(groups);
        setCompare((current) => {
          if (current === "team") return current;
          if (current && groups.some((g) => g.id === current)) return current;
          return defaultGroupId(sex);
        });
      })
      .catch(() => {
        if (!cancelled) setReferences([]);
      });
    return () => {
      cancelled = true;
    };
  }, [sex]);

  useEffect(() => {
    if (!sex || cmjCm === null || !compare) {
      setScore(null);
      setTeamBlocked(null);
      return;
    }
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      setTeamBlocked(null);
      try {
        if (compare === "team") {
          const response: JumpZScoreResponse = await getJumpZScoreTeam(athleteId);
          if (cancelled) return;
          if (response.available === false) {
            setScore(null);
            setTeamBlocked(teamReasonMessage(response.reason));
          } else {
            setScore(response);
            setTeamBlocked(null);
          }
        } else {
          const response = await getJumpZScoreByGroup(athleteId, compare);
          if (cancelled) return;
          setScore(response);
          setTeamBlocked(null);
        }
      } catch (err: unknown) {
        if (!cancelled) {
          setScore(null);
          setError(parseApiError(err, "No se pudo cargar el z-score."));
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [athleteId, compare, sex, cmjCm, refreshKey]);

  const compareLabel = useMemo(() => {
    if (isTeam) return "Plantel (equipo)";
    return references.find((g) => g.id === compare)?.name ?? score?.group_name ?? "—";
  }, [compare, references, score?.group_name, isTeam]);

  const activeRowKey = score ? nivelRowKey(score.nivel) : null;

  if (cmjCm === null) {
    return (
      <section className="rounded-2xl border border-slate-100 bg-white p-6 shadow-sm">
        <h2 className="mb-2 text-base font-semibold text-slate-700">Z-Score de CMJ</h2>
        <EmptyStateCard
          icon={<span className="text-2xl">📊</span>}
          title="Sin CMJ registrado"
          description="Registrá un CMJ para comparar con las referencias y el plantel."
        />
      </section>
    );
  }

  if (sex !== "F" && sex !== "M") {
    return (
      <section className="rounded-2xl border border-slate-100 bg-white p-6 shadow-sm">
        <h2 className="mb-2 text-base font-semibold text-slate-700">Z-Score de CMJ</h2>
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900" role="status">
          Para comparar con referencias por sexo, completá el{" "}
          <span className="font-medium">sexo</span> en la ficha del atleta (
          <Link
            href={`/atletas/${athleteId}`}
            className="font-semibold text-amber-950 underline underline-offset-2 hover:text-amber-800"
          >
            ir al perfil
          </Link>
          ).
        </div>
      </section>
    );
  }

  return (
    <section className="space-y-4 rounded-2xl border border-slate-100 bg-white p-6 shadow-sm">
      <h2 className="text-base font-semibold text-slate-700">Z-Score de CMJ</h2>

      <div className="max-w-md">
        <label htmlFor="jump-z-compare" className="mb-1 block text-xs font-medium text-slate-500">
          Comparar con
        </label>
        <select
          id="jump-z-compare"
          value={compare}
          onChange={(event) => setCompare(event.target.value)}
          className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900"
        >
          {references.map((group) => (
            <option key={group.id} value={group.id}>
              {group.name}
            </option>
          ))}
          {teamId != null ? <option value="team">Plantel (equipo)</option> : null}
        </select>
      </div>

      {teamBlocked ? (
        <p className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-600">{teamBlocked}</p>
      ) : null}
      {error ? <p className="text-sm text-red-600">{error}</p> : null}

      {loading && !score ? <LoadingCard message="Cargando z-score..." /> : null}

      {score ? (
        <>
          <p className="text-sm leading-relaxed text-slate-700">
            CMJ {formatCm(score.cmj)} cm
            {cmjDate ? ` (${formatDisplayDate(cmjDate)})` : ""} · Comparar con: {compareLabel} · Media{" "}
            {formatCm(score.media)} · SD {formatCm(score.sd)} · Diferencia {formatDiffCm(score.diferencia_cm)} cm · z{" "}
            {formatZ(score.z)} · {score.nivel}
            {isTeam && score.n != null ? ` · n=${score.n}` : ""}
          </p>

          <ZScoreBellAndBar zGrafico={score.z_grafico} zReal={score.z} />

          {!isTeam ? (
            <div className="overflow-x-auto rounded-xl border border-slate-200">
              <table className="min-w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50">
                    <th className="w-8 px-2 py-2" aria-hidden />
                    <th className="px-3 py-2 font-semibold text-slate-800">Nivel</th>
                    <th className="px-3 py-2 font-semibold text-slate-800">Corte (cm)</th>
                  </tr>
                </thead>
                <tbody>
                  <tr className="border-b border-slate-100 bg-white">
                    <td className="px-2 py-2">
                      <span className="block h-full min-h-[2rem] w-2 rounded-full bg-gradient-to-b from-red-500 via-amber-400 to-emerald-500" />
                    </td>
                    <td className="px-3 py-2 font-medium text-slate-800">Desviación estándar</td>
                    <td className="px-3 py-2 text-slate-700">{formatCm(score.sd)} cm</td>
                  </tr>
                  {COMPARISON_ROWS.map((row) => {
                    const active = activeRowKey === row.key;
                    const cmParts = row.zs
                      .map((z) => {
                        const cm = cutCm(score.cortes, z);
                        if (cm === null) return null;
                        if (row.gt) return `> ${formatCm(cm)} cm`;
                        if (row.lt) return `< ${formatCm(cm)} cm`;
                        return `${formatCm(cm)} cm`;
                      })
                      .filter(Boolean);
                    return (
                      <tr
                        key={row.key}
                        className={`border-b border-slate-100 ${active ? "bg-indigo-50" : "bg-white"}`}
                      >
                        <td className="px-2 py-2">
                          <span className="block h-full min-h-[2rem] w-2 rounded-full bg-gradient-to-b from-red-500 via-amber-400 to-emerald-500" />
                        </td>
                        <td className="px-3 py-2 font-medium text-slate-800">
                          {row.label}
                          <span className="ml-1 text-xs text-slate-500">
                            ({row.zs.map((z) => (z > 0 ? `+${z}` : z)).join(", ")})
                          </span>
                        </td>
                        <td className="px-3 py-2 text-slate-700">{cmParts.join(" · ") || "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Comparación con plantel: se muestran media, SD, z y diferencia (sin cuadro de referencia).</p>
          )}
        </>
      ) : null}

      <details
        className="rounded-xl border border-slate-200 bg-slate-50"
        open={showAllRefs}
        onToggle={(event) => setShowAllRefs((event.target as HTMLDetailsElement).open)}
      >
        <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-indigo-700">
          Ver todas las referencias
        </summary>
        <div className="overflow-x-auto border-t border-slate-200 bg-white px-2 pb-3 pt-2">
          <table className="min-w-max text-left text-xs text-slate-700">
            <thead>
              <tr className="border-b border-slate-200">
                <th className="sticky left-0 z-10 bg-white px-2 py-2 font-semibold">z</th>
                {references.map((group) => (
                  <th
                    key={group.id}
                    className={`px-2 py-2 font-semibold ${!isTeam && group.id === compare ? "bg-indigo-50 text-indigo-900" : ""}`}
                  >
                    {group.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-slate-100">
                <td className="sticky left-0 z-10 bg-white px-2 py-2 font-medium">SD</td>
                {references.map((group) => (
                  <td
                    key={group.id}
                    className={`px-2 py-2 ${!isTeam && group.id === compare ? "bg-indigo-50" : ""}`}
                  >
                    {formatCm(group.sd)}
                  </td>
                ))}
              </tr>
              <tr className="border-b border-slate-100">
                <td className="sticky left-0 z-10 bg-white px-2 py-2 font-medium">Media</td>
                {references.map((group) => (
                  <td
                    key={group.id}
                    className={`px-2 py-2 ${!isTeam && group.id === compare ? "bg-indigo-50" : ""}`}
                  >
                    {formatCm(group.media)}
                  </td>
                ))}
              </tr>
              {[3, 2, 1, 0, -1, -2, -3].map((z) => (
                <tr key={z} className="border-b border-slate-100">
                  <td className="sticky left-0 z-10 bg-white px-2 py-2 font-medium">
                    {z > 0 ? `+${z}` : z}
                  </td>
                  {references.map((group) => (
                    <td
                      key={group.id}
                      className={`px-2 py-2 ${!isTeam && group.id === compare ? "bg-indigo-50" : ""}`}
                    >
                      {(() => {
                        const cm = cutCm(group.cortes, z);
                        return cm === null ? "—" : formatCm(cm);
                      })()}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}