"use client";

import { Suspense } from "react";
import { SaltosModule } from "@/components/jumps/SaltosModule";
import { ModuleAthleteShell } from "@/components/modules/ModuleAthleteShell";

function SaltosContent() {
  return (
    <ModuleAthleteShell
      moduleTitle="Saltos"
      moduleEmoji="🦘"
      moduleDescription="Squat jump, CMJ, Abalakov y drop jump. Los índices se calculan con el último salto de cada tipo."
    >
      {({ athleteId, athlete }) => <SaltosModule athleteId={athleteId} athlete={athlete} />}
    </ModuleAthleteShell>
  );
}

export default function SaltosPage() {
  return (
    <Suspense fallback={<main className="mx-auto max-w-5xl px-4 py-8 text-sm text-slate-500">Cargando...</main>}>
      <SaltosContent />
    </Suspense>
  );
}
