"use client";

import { useState, type ReactNode } from "react";
import type { JumpType } from "@/lib/api/jumps";
import { JumpForm } from "./JumpForm";

const OPTIONS: Array<{ key: JumpType; label: string }> = [
  { key: "SJ", label: "SJ" },
  { key: "CMJ", label: "CMJ" },
  { key: "ABK", label: "ABK" },
  { key: "DJ", label: "Drop Jump" },
];

function FormPanel({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div className="mt-4 rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
      <div className="flex items-center justify-between gap-3 border-b border-slate-200 bg-slate-50 px-4 py-3">
        <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
        <button
          type="button"
          onClick={onClose}
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
          aria-label="Cerrar formulario"
        >
          <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>
      <div className="p-4">{children}</div>
    </div>
  );
}

export function JumpFormSelector({ athleteId, onSaved }: { athleteId: number; onSaved: () => void }) {
  const [selected, setSelected] = useState<JumpType | "">("");
  const active = OPTIONS.find((option) => option.key === selected);

  return (
    <div>
      <label htmlFor="jump-picker" className="mb-2 block text-xs font-medium text-slate-500">
        Tipo de salto
      </label>
      <select
        id="jump-picker"
        value={selected}
        onChange={(event) => setSelected(event.target.value as JumpType | "")}
        className="w-full max-w-md rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
      >
        <option value="">Elegí qué querés cargar…</option>
        {OPTIONS.map((option) => (
          <option key={option.key} value={option.key}>
            {option.label}
          </option>
        ))}
      </select>

      {active ? (
        <FormPanel title={active.label} onClose={() => setSelected("")}>
          <JumpForm key={active.key} athleteId={athleteId} jumpType={active.key} onSaved={onSaved} />
        </FormPanel>
      ) : null}
    </div>
  );
}
