"use client";

export default function SaltosError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="mx-auto max-w-5xl px-4 py-16">
      <h1 className="text-lg font-semibold text-slate-800">No se pudieron cargar los saltos</h1>
      <p className="mt-2 text-sm text-slate-600">
        Hubo un error al mostrar esta pantalla. El resto de la app sigue disponible.
      </p>
      <button
        type="button"
        onClick={() => reset()}
        className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
      >
        Reintentar
      </button>
    </main>
  );
}
