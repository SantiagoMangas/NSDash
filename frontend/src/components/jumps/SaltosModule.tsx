"use client";

import { useState } from "react";
import { EmptyStateCard } from "@/components/ui/EmptyStateCard";
import { useToast } from "@/contexts/ToastContext";
import { JumpFormSelector } from "./JumpFormSelector";
import { JumpHistory } from "./JumpHistory";
import { JumpIndexCards } from "./JumpIndexCards";
import { JumpTimelineChart } from "./JumpTimelineChart";
import { JumpCmjZScoreSection } from "./JumpCmjZScoreSection";
import type { Athlete } from "@/lib/types";

export function SaltosModule({
  athleteId,
  athlete,
}: {
  athleteId: number | null;
  athlete: Athlete | null;
}) {
  const [refreshKey, setRefreshKey] = useState(0);
  const { pushToast } = useToast();

  if (athleteId === null) {
    return (
      <EmptyStateCard
        icon={<span className="text-2xl">🦘</span>}
        title="Seleccioná un atleta"
        description="Elegí un atleta para registrar saltos y ver los índices."
      />
    );
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-100 bg-white p-6 shadow-sm">
        <h2 className="mb-1 text-base font-semibold text-slate-700">Registro</h2>
        <p className="mb-4 text-xs text-slate-400">
          Elegí un salto en el desplegable, completá el formulario y cerralo con la X cuando termines.
        </p>
        <JumpFormSelector
          athleteId={athleteId}
          onSaved={() => {
            setRefreshKey((key) => key + 1);
            pushToast("success", "Salto guardado");
          }}
        />
      </section>
      <JumpIndexCards athleteId={athleteId} refreshKey={refreshKey} />
      <JumpHistory
        athleteId={athleteId}
        refreshKey={refreshKey}
        onChanged={() => setRefreshKey((key) => key + 1)}
      />
      <JumpTimelineChart athleteId={athleteId} refreshKey={refreshKey} />
      <JumpCmjZScoreSection athleteId={athleteId} athlete={athlete} refreshKey={refreshKey} />
    </div>
  );
}
