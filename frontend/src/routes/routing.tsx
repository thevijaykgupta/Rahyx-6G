import { createFileRoute } from "@tanstack/react-router";
import { useCallback, useEffect, useState } from "react";
import { PageHeader, Panel, Sparkline, StatusPill } from "@/components/rahyx/primitives";
import { api, type SimRun, type SimNode } from "@/lib/api";

export const Route = createFileRoute("/routing")({
  head: () => ({ meta: [{ title: "Routing Simulator — RAHYX-6G" }] }),
  component: RoutingPage,
});

const SCENARIOS = ["good_low", "poor_low", "congested", "poor_congested", "malicious_relay", "node_failure", "changing_quality", "competing_flows"];
const POLICIES = ["A", "B", "C", "D", "D+"];

// 4x4 grid topology used by the simulator: node id n{row}_{col}
function pos(id: string) {
  const [r, c] = id.slice(1).split("_").map(Number);
  return { x: 100 + c * 200, y: 70 + r * 125 };
}

function nodeColor(n: SimNode) {
  if (n.flagged) return "#ef4444";
  if (n.trust_est > 0.7) return "#22c55e";
  if (n.trust_est > 0.45) return "#f5a524";
  return "#ef4444";
}

function RoutingPage() {
  const [scenario, setScenario] = useState("malicious_relay");
  const [policy, setPolicy] = useState("D");
  const [seed, setSeed] = useState(0);
  const [run, setRun] = useState<SimRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState<SimNode | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setRun(await api.simRun(scenario, policy, seed));
      setSelected(null);
    } catch (e) {
      setRun(null);
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [scenario, policy, seed]);

  useEffect(() => {
    load();
  }, [load]);

  const route = run?.messages.at(-1)?.route ?? [];
  const k = run?.kpi;
  const nodeById = Object.fromEntries((run?.nodes ?? []).map((n) => [n.id, n]));

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        eyebrow="Trust-Aware MANET · software simulation"
        title="Routing Simulator"
        description="Executed RAHYX-6G discrete-event run (simplified channel model, not a real or standards-compliant network)."
        actions={
          <>
            <select value={scenario} onChange={(e) => setScenario(e.target.value)} className="data rounded-md border border-border bg-surface px-2 py-1.5 text-[11px]">
              {SCENARIOS.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
            <select value={policy} onChange={(e) => setPolicy(e.target.value)} className="data rounded-md border border-border bg-surface px-2 py-1.5 text-[11px]">
              {POLICIES.map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
            <button onClick={() => setSeed((s) => s + 1)} className="data rounded-md border border-border bg-surface px-3 py-1.5 text-[11px] hover:bg-surface-elevated">
              Seed {seed} → {seed + 1}
            </button>
            <StatusPill tone={error ? "danger" : loading ? "muted" : "success"}>{error ? "error" : loading ? "running…" : "measured"}</StatusPill>
          </>
        }
      />
      <div className="grid min-h-0 flex-1 grid-cols-12 gap-3 p-3">
        <Panel title="Topology" subtitle="Colour = trust estimate (red = flagged). Blue = route of the last message." className="col-span-12 xl:col-span-9" padded={false}>
          <div className="relative h-[520px] w-full bg-background scanline">
            {error && <div className="p-4 text-[12px] text-danger">Simulation request failed: {error}</div>}
            <svg viewBox="0 0 800 520" className="absolute inset-0 h-full w-full">
              {(run?.links ?? []).map((l, i) => {
                const A = pos(l.u);
                const B = pos(l.v);
                return <line key={i} x1={A.x} y1={A.y} x2={B.x} y2={B.y} stroke={l.true_expected_loss > 0.2 ? "#7f1d1d" : "#1f2125"} strokeWidth={1} />;
              })}
              {route.map((id, i) => {
                if (i === route.length - 1) return null;
                const A = pos(id);
                const B = pos(route[i + 1]);
                return (
                  <g key={`r-${i}`}>
                    <line x1={A.x} y1={A.y} x2={B.x} y2={B.y} stroke="#4f7cff" strokeWidth={2} strokeOpacity={0.8} />
                    <circle r={2.5} fill="#4f7cff">
                      <animateMotion dur={`${2 + i * 0.3}s`} repeatCount="indefinite" path={`M ${A.x} ${A.y} L ${B.x} ${B.y}`} />
                    </circle>
                  </g>
                );
              })}
              {(run?.nodes ?? []).map((n) => {
                const p = pos(n.id);
                const c = nodeColor(n);
                return (
                  <g key={n.id} onClick={() => setSelected(n)} style={{ cursor: "pointer" }}>
                    <circle cx={p.x} cy={p.y} r={14} fill={c} fillOpacity={0.1} />
                    <circle cx={p.x} cy={p.y} r={7} fill={c} fillOpacity={0.85} stroke={n.role === "benign" ? "#0a0b0d" : "#f5a524"} strokeWidth={n.role === "benign" ? 1.5 : 3} />
                    <text x={p.x} y={p.y + 24} textAnchor="middle" fontSize="9" fill="#9ca3af" fontFamily="JetBrains Mono">
                      {n.id}
                      {n.role !== "benign" ? ` (${n.role})` : ""}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
          <div className="grid grid-cols-4 gap-3 border-t border-border p-3">
            <KPI label="Delivered" value={k ? (100 * k.delivery_rate).toFixed(0) : "—"} unit="% msgs" tone="success" />
            <KPI label="Packet PDR" value={k ? (100 * k.pdr).toFixed(1) : "—"} unit="%" tone="primary" />
            <KPI label="Latency" value={k?.mean_latency_s != null ? (1000 * k.mean_latency_s).toFixed(0) : "—"} unit="ms" tone="warning" />
            <KPI label="Overhead" value={k ? k.mean_overhead_ratio.toFixed(1) : "—"} unit="x payload" tone="primary" />
          </div>
        </Panel>

        <div className="col-span-12 flex flex-col gap-3 xl:col-span-3">
          <Panel title="Node Detail">
            {selected ? (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="data text-[14px] font-semibold">{selected.id}</span>
                  <span className="data rounded-full border px-2 py-0.5 text-[10px] uppercase tracking-wider" style={{ color: nodeColor(selected), borderColor: `${nodeColor(selected)}40` }}>
                    {selected.flagged ? "flagged" : selected.role}
                  </span>
                </div>
                <Row label="Trust estimate" value={selected.trust_est.toFixed(3)} />
                <Row label="Evidence (decayed obs.)" value={selected.evidence.toFixed(1)} />
                <Row label="Ground-truth role" value={selected.role} />
                <Row label="Energy spent" value={`${selected.energy_spent_mj.toFixed(1)} mJ`} />
              </div>
            ) : (
              <div className="text-[12px] text-foreground-subtle">Select a node in the topology to inspect.</div>
            )}
          </Panel>
          <Panel title="Controller Decisions" subtitle="route, packet size, FEC group, ARQ rounds">
            <div className="data max-h-48 space-y-1 overflow-auto text-[10.5px]">
              {(run?.decisions ?? []).filter((d) => !d.retransmit).slice(0, 30).map((d, i) => (
                <div key={i} className="border-b border-border/50 py-1 last:border-b-0">
                  <span className="text-foreground">t={d.t.toFixed(1)}s m{d.msg}</span>{" "}
                  <span className="text-foreground-muted">
                    {d.packet_size}B k={d.fec_k} R={d.max_rounds}
                    {d.p_success_est != null ? ` p̂=${d.p_success_est}` : ""} {d.flag ?? ""} {d.route_changed ? "↺ route" : ""}
                  </span>
                </div>
              ))}
            </div>
          </Panel>
          <Panel title="Per-message delivery" subtitle="1 = payload hash verified, 0 = failed">
            <Sparkline values={(run?.messages ?? []).map((m) => (m.delivered ? 1 : 0))} tone="primary" height={60} />
            {run?.detection && (
              <div className="data mt-2 text-[10.5px] text-foreground-muted">
                detection: TP {run.detection.tp} · FP {run.detection.fp} · FN {run.detection.fn}
                {run.recovery_time_s != null ? ` · recovery ${run.recovery_time_s.toFixed(2)} s` : ""}
              </div>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
}

function KPI({ label, value, unit, tone }: { label: string; value: string; unit: string; tone: "success" | "warning" | "primary" }) {
  const color = { success: "text-success", warning: "text-warning", primary: "text-primary" }[tone];
  return (
    <div className="rounded-md border border-border bg-background p-3">
      <div className="data text-[10px] uppercase tracking-wider text-foreground-subtle">{label}</div>
      <div className="mt-1 flex items-baseline gap-1">
        <span className={`data text-[22px] font-semibold ${color}`}>{value}</span>
        <span className="data text-[11px] text-foreground-muted">{unit}</span>
      </div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between text-[12px]">
      <span className="text-foreground-muted">{label}</span>
      <span className="data text-foreground">{value}</span>
    </div>
  );
}
