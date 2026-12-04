"use client";

import { useState } from "react";
import { DateInputWithDisplay } from "@/components/ui/DateInputWithDisplay";
import { createJumpLog, type JumpType } from "@/lib/api/jumps";
import {
  compactFieldLabelClassName,
  compactFieldWrapClassName,
  compactFieldsRowClassName,
  compactInputClassName,
} from "@/lib/compactForm";
import { getTodayDate } from "@/lib/date";
import { parseApiError } from "@/lib/utils";

type Props = {
  athleteId: number;
  jumpType: JumpType;
  onSaved: () => void;
};

const HEIGHT_MAX_CM = 150;
const BOX_MAX_CM = 150;
const CONTACT_MIN_MS = 20;
const CONTACT_MAX_MS = 2000;

function positiveNumber(raw: string, max?: number): number | null {
  const value = Number(raw.trim().replace(",", "."));
  if (!Number.isFinite(value) || value <= 0) return null;
  if (max !== undefined && value > max) return null;
  return value;
}

function contactMs(raw: string): number | null {
  const value = Number(raw.trim().replace(",", "."));
  if (!Number.isFinite(value) || value < CONTACT_MIN_MS || value > CONTACT_MAX_MS) return null;
  return value;
}

export function JumpForm({ athleteId, jumpType, onSaved }: Props) {
  const isDrop = jumpType === "DJ";
  const [date, setDate] = useState(getTodayDate);
  const [heightCm, setHeightCm] = useState("");
  const [boxHeightCm, setBoxHeightCm] = useState("");
  const [contactTimeMs, setContactTimeMs] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const height = positiveNumber(heightCm, HEIGHT_MAX_CM);
  const box = positiveNumber(boxHeightCm, BOX_MAX_CM);
  const contact = isDrop ? contactMs(contactTimeMs) : null;
  const canSave = Boolean(date) && height !== null && (!isDrop || (box !== null && contact !== null));

  const submit = async () => {
    if (!canSave || height === null) return;
    setSaving(true);
    setError(null);
    try {
      await createJumpLog(athleteId, {
        date,
        jump_type: jumpType,
        height_cm: height,
        ...(isDrop && box !== null && contact !== null
          ? { box_height_cm: box, contact_time_ms: contact }
          : {}),
      });
      setHeightCm("");
      setBoxHeightCm("");
      setContactTimeMs("");
      onSaved();
    } catch (err: unknown) {
      setError(parseApiError(err, "No se pudo guardar el salto."));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
      className="space-y-3"
    >
      <div className={compactFieldsRowClassName()}>
        <div className={compactFieldWrapClassName("date")}>
          <DateInputWithDisplay
            id={`jump-date-${jumpType}`}
            label="Fecha"
            value={date}
            onChange={setDate}
            showFormatHint={false}
            className={compactInputClassName()}
          />
        </div>
        {isDrop ? (
          <>
            <NumberField
              id="jump-box"
              label="Altura del cajón (cm)"
              value={boxHeightCm}
              onChange={setBoxHeightCm}
              max={BOX_MAX_CM}
            />
            <NumberField
              id="jump-contact"
              label="Tiempo de contacto (ms)"
              value={contactTimeMs}
              onChange={setContactTimeMs}
              min={CONTACT_MIN_MS}
              max={CONTACT_MAX_MS}
            />
          </>
        ) : null}
        <NumberField
          id={`jump-height-${jumpType}`}
          label="Altura (cm)"
          value={heightCm}
          onChange={setHeightCm}
          max={HEIGHT_MAX_CM}
        />
        <button
          type="submit"
          disabled={!canSave || saving}
          className="inline-flex h-[38px] items-center justify-center rounded-lg bg-indigo-600 px-4 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60 sm:mb-0"
        >
          {saving ? "Guardando..." : "Guardar"}
        </button>
      </div>
      {error ? (
        <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      ) : null}
    </form>
  );
}

function NumberField({
  id,
  label,
  value,
  onChange,
  min,
  max,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  min?: number;
  max?: number;
}) {
  return (
    <div className={compactFieldWrapClassName("numeric")}>
      <label htmlFor={id} className={compactFieldLabelClassName()}>
        {label}
      </label>
      <input
        id={id}
        type="number"
        inputMode="decimal"
        step="any"
        min={min}
        max={max}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={compactInputClassName()}
      />
    </div>
  );
}
