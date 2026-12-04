export const Z_MIN = -4;
export const Z_MAX = 4;
export const ZSCORE_CHART_WIDTH = 1000;
export const ZSCORE_CHART_HEIGHT = 240;
export const ZSCORE_PAD_X = 48;
export const ZSCORE_PAD_Y = 36;
export const Z_AXIS_TICKS = [-4, -3, -2, -1, 0, 1, 2, 3, 4] as const;

export function zScorePadRatio(): number {
  return ZSCORE_PAD_X / ZSCORE_CHART_WIDTH;
}

export function triangleLeftPercent(zGrafico: number): number {
  const clamped = Math.min(Z_MAX, Math.max(Z_MIN, zGrafico));
  return ((clamped - Z_MIN) / (Z_MAX - Z_MIN)) * 100;
}

export function nivelRowKey(nivel: string): string {
  const text = nivel.toLowerCase();
  if (text.startsWith("outlier")) return "outlier";
  if (text.startsWith("óptimo") || text.startsWith("optimo")) return "optimo";
  if (text.startsWith("media")) return "media";
  if (text.startsWith("bajo")) return "bajo";
  if (text.startsWith("deficiente")) return "deficiente";
  return "media";
}

export function formatZ(z: number): string {
  return z.toLocaleString("es-AR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function formatDiffCm(diff: number): string {
  const prefix = diff > 0 ? "+" : "";
  return `${prefix}${diff.toLocaleString("es-AR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}`;
}

export function teamReasonMessage(reason: string): string {
  if (reason.includes("menos de 2")) {
    return "Hace falta el último CMJ de al menos dos atletas del plantel para comparar.";
  }
  if (reason.includes("desvío poblacional") || reason.includes("SD")) {
    return "Todos los CMJ del plantel son iguales; no hay dispersión para calcular la comparación.";
  }
  if (reason.includes("no tiene equipo")) {
    return "Este atleta no está asignado a un equipo.";
  }
  if (reason.includes("no tiene CMJ")) {
    return "Registrá un CMJ para comparar con el plantel.";
  }
  return reason;
}

export function defaultGroupId(sex: "F" | "M"): string {
  return sex === "F" ? "f_hockey_sub19" : "m_hockey_sub19";
}

/** Campana estándar (altura relativa). */
export function normalBellPoints(step = 0.08): Array<{ z: number; y: number }> {
  const points: Array<{ z: number; y: number }> = [];
  for (let z = Z_MIN; z <= Z_MAX + step / 2; z += step) {
    points.push({ z, y: Math.exp(-0.5 * z * z) });
  }
  return points;
}

export function zToSvgX(
  z: number,
  width: number = ZSCORE_CHART_WIDTH,
  pad: number = ZSCORE_PAD_X,
): number {
  const clamped = Math.min(Z_MAX, Math.max(Z_MIN, z));
  return pad + ((clamped - Z_MIN) / (Z_MAX - Z_MIN)) * (width - pad * 2);
}