"use client";

import { Component, type ReactNode } from "react";

type Props = { title: string; children: ReactNode };
type State = { error: Error | null; nonce: number };

export class SectionBoundary extends Component<Props, State> {
  state: State = { error: null, nonce: 0 };

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <section className="rounded-2xl border border-red-100 bg-white p-6 shadow-sm">
          <h2 className="text-base font-semibold text-slate-700">{this.props.title}</h2>
          <p className="mt-2 text-sm text-slate-600">No se pudo mostrar esta sección.</p>
          <button
            type="button"
            onClick={() => this.setState((current) => ({ error: null, nonce: current.nonce + 1 }))}
            className="mt-3 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Reintentar
          </button>
        </section>
      );
    }
    return <div key={this.state.nonce}>{this.props.children}</div>;
  }
}
