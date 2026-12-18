import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { api, type SimResults } from "@/lib/api";
import { PageHeader, Panel } from "@/components/rahyx/primitives";

export const Route = createFileRoute("/research")({
  head: () => ({ meta: [{ title: "Research Results — RAHYX-6G" }] }),
  component: ResearchPage,
});

function ResearchPage() {
  return (
    <div className="flex h-full flex-col">
      <PageHeader
        eyebrow="Measured results"
        title="Research Results"
        description="Saved RAHYX-6G experiment outputs (results/rahyx6g). Software simulation; nothing on this page is generated in the browser."
      />
      <MeasuredResults />
    </div>
  );
}

const POLS = ["A", "B", "C", "D", "D+"];
const fmt = (st?: { mean: number | null; ci95: number | null }, k = 1, d = 2) =>
  st?.mean == null ? "—" : `${(st.mean * k).toFixed(d)}${st.ci95 != null ? ` ±${(st.ci95 * k).toFixed(d)}` : ""}`;

function MeasuredResults() {
  const [res, setRes] = useState<SimResults | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.simResults().then(setRes).catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, []);
  const scenarios = res ? [...new Set(Object.keys(res.summary).map((k) => k.split("|")[0]))] : [];
  return (
    <div className="px-3 pt-3">
      <Panel
        title="Measured results — RAHYX-6G simulation"
        subtitle={res ? `End-to-end payload recovery (mean ±95% CI over ${String((res.config as { seeds?: number[] })?.seeds?.length ?? "?")} seeds; software simulation)` : "loading…"}
      >
        {error ? (
          <div className="text-[12px] text-danger">Results unavailable: {error}</div>
        ) : !res ? null : (
          <div className="overflow-auto">
            <table className="data w-full text-[11px]">
              <thead>
                <tr className="text-foreground-subtle">
                  <th className="py-1 text-left">scenario</th>
                  {POLS.map((p) => (
                    <th key={p} className="py-1 text-right">{p}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {scenarios.map((s) => (
                  <tr key={s} className="border-t border-border/50">
                    <td className="py-1">{s}</td>
                    {POLS.map((p) => (
                      <td key={p} className="py-1 text-right">{fmt(res.summary[`${s}|${p}`]?.e2e_success)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt-2 text-[11px] text-foreground-muted">
              A shortest path + fixed reliability · B trust-aware + fixed · C shortest + adaptive · D trust-aware + adaptive · D+ D with
              predictive twin. Full tables: results/rahyx6g/summary.csv, docs/RAHYX6G_RESULTS.md.
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}
