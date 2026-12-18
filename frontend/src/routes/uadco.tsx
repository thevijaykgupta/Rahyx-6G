import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { PageHeader, Panel } from "@/components/rahyx/primitives";

export const Route = createFileRoute("/uadco")({
  head: () => ({ meta: [{ title: "UADCO-6G — RAHYX-6G" }] }),
  component: UadcoPage,
});

const API = import.meta.env.VITE_API_URL || "http://localhost:8001";
const SCEN = ["sudden_degradation", "grey_hole", "black_hole", "malicious_relay", "congested", "poor_congested", "good_low", "changing_quality", "node_failure"];

type Kpi = Record<string, number | null>;
interface TwinEntry { point: number; ub: number; sigma: number; alpha_t: number; n_cal: number; drift: boolean; coverage: number | null }
interface Decision { t: number; msg: number; route: string[] | null; packet_size: number; fec_k: number; max_rounds: number; dual?: boolean; p_success_est?: number; exp_bytes?: number; flag?: string | null; n_candidate_routes?: number }
interface RunOut { kpi: Kpi; decisions: Decision[]; twin: Record<string, TwinEntry | null> | null; true_expected_loss: Record<string, number> }
interface Resp { source: string; scenario: string; seed: number; runs: Record<string, RunOut> }
interface Saved { pareto?: { points: Record<string, { delivery: number; energy_per_offered_msg_j: number }>; pareto_front: string[] } }

const f = (v: number | null | undefined, d = 3) => (v == null ? "—" : v.toFixed(d));

function UadcoPage() {
  const [scenario, setScenario] = useState("sudden_degradation");
  const [seed, setSeed] = useState(0);
  const [data, setData] = useState<Resp | null>(null);
  const [saved, setSaved] = useState<Saved | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const run = () => {
    setBusy(true); setError(null);
    fetch(`${API}/api/uadco/run?scenario=${scenario}&seed=${seed}&messages=12`)
      .then((r) => (r.ok ? r.json() : r.text().then((t) => Promise.reject(new Error(t)))))
      .then(setData).catch((e) => setError(e instanceof Error ? e.message : String(e))).finally(() => setBusy(false));
  };
  useEffect(run, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { fetch(`${API}/api/uadco/results`).then((r) => (r.ok ? r.json() : null)).then(setSaved).catch(() => setSaved(null)); }, []);

  const U = data?.runs["U-full"];
  const links = U?.twin ? Object.entries(U.twin).filter(([, v]) => v).sort((a, b) => (b[1]!.ub - a[1]!.ub)).slice(0, 10) : [];
  return (
    <div className="flex h-full flex-col">
      <PageHeader
        eyebrow="Phase 2 · research prototype · software simulation"
        title="UADCO-6G orchestrator"
        description="Uncertainty-aware digital twin + joint route/reliability orchestration compared with the existing controller D on the same seed. All values come from an executed run on the backend; see docs/UADCO_ALGORITHM.md. Saved results show the controller is not uniformly better (higher energy, lower latency)."
      />
      <div className="space-y-3 px-3 pt-3">
        <Panel title="Run" subtitle="executes D, U-noUQ and U-full (12 messages)">
          <div className="flex flex-wrap items-center gap-2 text-[12px]">
            <select className="rounded border border-border bg-transparent px-2 py-1" value={scenario} onChange={(e) => setScenario(e.target.value)}>
              {SCEN.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
            <input type="number" min={0} className="w-20 rounded border border-border bg-transparent px-2 py-1" value={seed} onChange={(e) => setSeed(Number(e.target.value))} />
            <button className="rounded border border-border px-3 py-1 hover:bg-white/5" onClick={run} disabled={busy}>{busy ? "running…" : "Run"}</button>
            {error && <span className="text-danger">{error}</span>}
          </div>
        </Panel>
        {data && (
          <Panel title="Service-level KPIs (same seed)" subtitle={data.source}>
            <table className="data w-full text-[11px]">
              <thead><tr className="text-foreground-subtle"><th className="py-1 text-left">metric</th>{Object.keys(data.runs).map((c) => <th key={c} className="py-1 text-right">{c}</th>)}</tr></thead>
              <tbody>
                {["delivery", "latency_s", "energy_j_per_delivered_msg", "retx", "overhead_ratio", "malicious_exposure", "decide_ms", "infeasible_decisions"].map((m) => (
                  <tr key={m} className="border-t border-border/50"><td className="py-1">{m}</td>{Object.values(data.runs).map((r, i) => <td key={i} className="py-1 text-right">{f(r.kpi[m], m === "retx" || m === "infeasible_decisions" ? 0 : 3)}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </Panel>
        )}
        {U && (
          <Panel title="Digital-twin state at end of run (U-full)" subtitle="forecast = Kalman point; ub = ACI-calibrated upper bound on window loss (target miscoverage 0.1); truth = simulator expected loss (evaluation only)">
            <table className="data w-full text-[11px]">
              <thead><tr className="text-foreground-subtle"><th className="py-1 text-left">link</th><th className="text-right">forecast</th><th className="text-right">upper bound</th><th className="text-right">truth</th><th className="text-right">observed cover</th><th className="text-right">n_cal</th><th className="text-right">drift</th></tr></thead>
              <tbody>
                {links.map(([k, v]) => { const [a, b] = k.split("->"); const tr = U.true_expected_loss[a < b ? k : `${b}->${a}`]; return (
                  <tr key={k} className="border-t border-border/50"><td className="py-1">{k}</td><td className="text-right">{f(v!.point)}</td><td className="text-right">{f(v!.ub)}</td><td className="text-right">{f(tr)}</td><td className="text-right">{f(v!.coverage, 2)}</td><td className="text-right">{v!.n_cal}</td><td className="text-right">{v!.drift ? "WARN" : "ok"}</td></tr>); })}
              </tbody>
            </table>
          </Panel>
        )}
        {U && (
          <Panel title="Controller decisions (U-full, first 12)" subtitle="route · packet size · XOR-FEC group · ARQ rounds · dual path · estimated delivery probability">
            <table className="data w-full text-[11px]">
              <thead><tr className="text-foreground-subtle"><th className="py-1 text-left">t</th><th className="text-left">route</th><th className="text-right">size</th><th className="text-right">fec_k</th><th className="text-right">rounds</th><th className="text-right">dual</th><th className="text-right">p_est</th><th className="text-right">flag</th></tr></thead>
              <tbody>
                {U.decisions.filter((d) => d.route).slice(0, 12).map((d, i) => (
                  <tr key={i} className="border-t border-border/50"><td className="py-1">{d.t.toFixed(1)}</td><td>{d.route!.join("→")}</td><td className="text-right">{d.packet_size}</td><td className="text-right">{d.fec_k}</td><td className="text-right">{d.max_rounds}</td><td className="text-right">{d.dual ? "yes" : "no"}</td><td className="text-right">{f(d.p_success_est)}</td><td className="text-right">{d.flag ?? ""}</td></tr>
                ))}
              </tbody>
            </table>
          </Panel>
        )}
        {saved?.pareto && (
          <Panel title="Saved Pareto points (results/phase2/e_pareto)" subtitle="mean over evaluation scenarios, 30 seeds; energy per offered message vs delivery; front members marked ★">
            <table className="data w-full text-[11px]">
              <thead><tr className="text-foreground-subtle"><th className="py-1 text-left">config@target</th><th className="text-right">delivery</th><th className="text-right">energy / offered msg [J]</th><th className="text-right">front</th></tr></thead>
              <tbody>
                {Object.entries(saved.pareto.points).sort().map(([k, v]) => (
                  <tr key={k} className="border-t border-border/50"><td className="py-1">{k}</td><td className="text-right">{f(v.delivery)}</td><td className="text-right">{f(v.energy_per_offered_msg_j)}</td><td className="text-right">{saved.pareto!.pareto_front.includes(k) ? "★" : ""}</td></tr>
                ))}
              </tbody>
            </table>
          </Panel>
        )}
      </div>
    </div>
  );
}
