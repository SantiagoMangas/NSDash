"use client";

import { useEffect, useMemo, useState } from "react";
import { MetricsCollapsibleHistory } from "@/components/resistencia/metrics/MetricsCollapsibleHistory";
import { DateInputWithDisplay } from "@/components/ui/DateInputWithDisplay";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { EmptyStateCard } from "@/components/ui/EmptyStateCard";
import { LoadingCard } from "@/components/ui/LoadingCard";
import { deleteJumpLog, listJumpLogs, type JumpLog, type JumpType } from "@/lib/api/jumps";
import { formatDisplayDate } from "@/lib/date";
import { parseApiError } from "@/lib/utils";

const INITIAL_VISIBLE = 3;
const VISIBLE_STEP = 3;

const TYPE_OPTIONS: Array<{ value: "" | JumpType; label: string }> = [
  { value: "", label: "Todos" },
  { value: "SJ", label: "SJ" },
  { value: "CMJ", label: "CMJ" },
  { value: "ABK", label: "ABK" },
  { value: "DJ", label: "Drop Jump" },
];

function typeLabel(jumpType: JumpType): string {
  return jumpType === "DJ" ? "Drop Jump" : jumpType;
}

function formatCm(value: number): string {
  return value.toLocaleString("es-AR", { maximumFractionDigits: 1 });
}

export function JumpHistory({
  athleteId,
  refreshKey,
  onChanged,
}: {
  athleteId: number;
  refreshKey: number;
  onChanged: () => void;
}) {
  const [sectionOpen, setSectionOpen] = useState(false);
  const [logs, setLogs] = useState<JumpLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [jumpType, setJumpType] = useState<"" | JumpType>("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [visibleCount, setVisibleCount] = useState(INITIAL_VISIBLE);
  const [deleteTargetId, setDeleteTargetId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const rangeInvalid = Boolean(dateFrom && dateTo && dateFrom > dateTo);

  useEffect(() => {
    setVisibleCount(INITIAL_VISIBLE);
  }, [jumpType, dateFrom, dateTo, athleteId, refreshKey]);

  useEffect(() => {
    if (rangeInvalid) {
      setLogs([]);
      setLoading(false);
      return;
    }
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await listJumpLogs(athleteId, {
          jumpType: jumpType || undefined,
          dateFrom: dateFrom || undefined,
          dateTo: dateTo || undefined,
        });
        if (!cancelled) setLogs(data);
      } catch (err: unknown) {
        if (!cancelled) {
          setLogs([]);
          setError(parseApiError(err, "No se pudo cargar el historial de saltos."));
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [athleteId, refreshKey, jumpType, dateFrom, dateTo, rangeInvalid]);

  const visible = useMemo(() => logs.slice(0, visibleCount), [logs, visibleCount]);
  const canShowMore = visibleCount < logs.length;
  const canShowLess = visibleCount > INITIAL_VISIBLE;

  const countLabel =
    !loading && !rangeInvalid && logs.length > 0
      ? `${logs.length} registro${logs.length === 1 ? "" : "s"}`
      : null;

  const confirmDelete = async () => {
    if (deleteTargetId === null || deletingId !== null) return;
    const jumpId = deleteTargetId;
    setDeletingId(jumpId);
    setError(null);
    try {
      await deleteJumpLog(jumpId);
      setDeleteTargetId(null);
      onChanged();
    } catch (err: unknown) {
      setError(parseApiError(err, "No se pudo eliminar el salto."));
    } finally {
      setDeletingId(null);
    }
  };

  const body = (
    <>
      <div className="border-b border-slate-200 bg-slate-50 px-4 py-3 sm:px-6 sm:py-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end">
          <div className="min-w-[8rem]">
            <label htmlFor="jump-history-type" className="mb-1 block text-xs font-medium text-slate-500">
              Tipo
            </label>
            <select
              id="jump-history-type"
              value={jumpType}
              onChange={(event) => setJumpType(event.target.value as "" | JumpType)}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900"
            >
              {TYPE_OPTIONS.map((option) => (
                <option key={option.label} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <DateInputWithDisplay
            id="jump-history-from"
            label="Desde"
            value={dateFrom}
            onChange={setDateFrom}
            showFormatHint={false}
            wrapperClassName="min-w-[10.5rem]"
            className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
          />
          <DateInputWithDisplay
            id="jump-history-to"
            label="Hasta"
            value={dateTo}
            onChange={setDateTo}
            showFormatHint={false}
            wrapperClassName="min-w-[10.5rem]"
            className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
          />
        </div>
        {rangeInvalid ? (
          <p className="mt-2 text-xs text-red-600">La fecha desde no puede ser posterior a la fecha hasta.</p>
        ) : null}
      </div>

      {loading ? (
        <div className="p-6">
          <LoadingCard />
        </div>
      ) : error ? (
        <div className="p-6">
          <EmptyStateCard icon={<span className="text-2xl">⚠️</span>} title="Error" description={error} />
        </div>
      ) : logs.length === 0 ? (
        <div className="p-6">
          <EmptyStateCard
            icon={<span className="text-2xl">📋</span>}
            title="Sin saltos en este filtro"
            description="Registrá un salto o ampliá el rango de fechas."
          />
        </div>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm text-slate-700">
              <thead className="bg-slate-100 text-slate-900">
                <tr>
                  <th className="px-4 py-3">Fecha</th>
                  <th className="px-4 py-3">Tipo</th>
                  <th className="px-4 py-3">Altura (cm)</th>
                  <th className="px-4 py-3">Cajón</th>
                  <th className="px-4 py-3">Contacto</th>
                  <th className="px-4 py-3">Acciones</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((log) => (
                  <tr key={log.id} className="border-t border-slate-100 bg-white">
                    <td className="px-4 py-3">{formatDisplayDate(log.date)}</td>
                    <td className="px-4 py-3">{typeLabel(log.jump_type)}</td>
                    <td className="px-4 py-3">{formatCm(log.height_cm)}</td>
                    <td className="px-4 py-3">
                      {log.box_height_cm === null ? "—" : `${formatCm(log.box_height_cm)} cm`}
                    </td>
                    <td className="px-4 py-3">
                      {log.contact_time_ms === null ? "—" : `${formatCm(log.contact_time_ms)} ms`}
                    </td>
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => setDeleteTargetId(log.id)}
                        disabled={deletingId === log.id}
                        className="rounded-full border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-700 transition hover:bg-red-100 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {deletingId === log.id ? "Eliminando..." : "Eliminar"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {canShowMore || canShowLess ? (
            <div className="flex flex-wrap gap-4 border-t border-slate-200 bg-slate-50 px-6 py-3">
              {canShowMore ? (
                <button
                  type="button"
                  onClick={() =>
                    setVisibleCount((count) => Math.min(count + VISIBLE_STEP, logs.length))
                  }
                  className="text-sm font-medium text-indigo-600 hover:text-indigo-800"
                >
                  Ver más ({Math.min(VISIBLE_STEP, logs.length - visibleCount)} más)
                </button>
              ) : null}
              {canShowLess ? (
                <button
                  type="button"
                  onClick={() =>
                    setVisibleCount((count) => Math.max(INITIAL_VISIBLE, count - VISIBLE_STEP))
                  }
                  className="text-sm font-medium text-slate-600 hover:text-slate-800"
                >
                  Ver menos
                </button>
              ) : null}
            </div>
          ) : null}
        </>
      )}
    </>
  );

  return (
    <>
      <MetricsCollapsibleHistory
        title="Historial"
        subtitle="Saltos registrados del atleta."
        open={sectionOpen}
        onToggle={() => setSectionOpen((prev) => !prev)}
        countLabel={countLabel}
      >
        {body}
      </MetricsCollapsibleHistory>

      <ConfirmDialog
        open={deleteTargetId !== null}
        title="Eliminar salto"
        description="Se borrará este registro del historial. Esta acción no se puede deshacer."
        confirmLabel="Sí, eliminar"
        isLoading={deletingId !== null}
        onCancel={() => {
          if (deletingId === null) setDeleteTargetId(null);
        }}
        onConfirm={() => void confirmDelete()}
      />
    </>
  );
}