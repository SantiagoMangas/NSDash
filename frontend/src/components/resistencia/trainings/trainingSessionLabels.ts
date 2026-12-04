/**
 * Textos por calculadora (no reutilizar etiquetas entre metodologías distintas).
 * - Distancia fija → tiempo: HIIT corto/largo, RSA
 * - Tiempo fijo → distancia: HIIT Continuo («Distancia (calc.)»)
 * - Tiempo fijo → distancia por intervalo: MAS Training
 * - Distancia trabajo/pausa → tiempo: Tempo Run
 */

export const inlineTiempoTrabajoLabel = "Tiempo de trabajo";
export const inlineTiempoPausaLabel = "Tiempo de pausa";

export const distanciaResultLabels = {
  hiitContinuo: "Distancia (calc.)",
  masTraining: "Distancia por intervalo",
} as const;