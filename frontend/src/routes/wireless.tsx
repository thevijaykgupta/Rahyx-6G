import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { PageHeader, Panel, StatusPill } from "@/components/rahyx/primitives";

export const Route = createFileRoute("/wireless")({
  head: () => ({ meta: [{ title: "Wireless PHY — RAHYX-6G" }] }),
  component: WirelessPage,
});

const API = import.meta.env.VITE_API_URL || "http://localhost:8001";

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${API}${path}`);
  if (!r.ok) throw new Error((await r.text()) || r.statusText);
  return r.json();
}

type LB = { points: { d_m: number; snr_db: number; capacity_bps: number; absorption_db: number }[]; max_range_m: number; absorption_spectrum: { f_ghz: number; absorption_db_per_km: number }[] };
type Pat = { theta_deg: number[]; gain_db: number[]; peak_gain_db: number; hpbw_deg: number };
type Ris = { rows: { elements: number; no_ris_db: number; random_phase_db: number; optimised_db: number }[]; phases_16x16_rad: number[][] };
type Mob = { timeline: { t: number; x: number; y: number; serving: string | null; sinr_db: number | null }[]; handover_events: { t: number; from: string; to: string; ok: boolean }[]; handover_stats: Record<string, number>; aps: { id: string; x: number; y: number }[] };
type Stat = { mean: number | null; ci95: number | null; n: number };
type Res = { summary: Record<string, Record<string, Stat>>; paired: Record<string, Record<string, unknown>>; run_info?: { seeds: number[]; messages_per_run: number } };

function Line({ xs, ys, w = 360, h = 150, color = "#4f7cff", yLabel = "", xLabel = "", hline }: { xs: number[]; ys: number[]; w?: number; h?: number; color?: string; yLabel?: string; xLabel?: string; hline?: number }) {
  const ok = ys.map((y, i) => [xs[i], y]).filter(([, y]) => Number.isFinite(y));
  if (!ok.length) return <div className="text-[11px] text-foreground-subtle">no data</div>;
  const x0 = Math.min(...ok.map((p) => p[0])), x1 = Math.max(...ok.map((p) => p[0]));
  const yv = ok.map((p) => p[1]).concat(hline != null ? [hline] : []);
  const y0 = Math.min(...yv), y1 = Math.max(...yv);
  const X = (x: number) => 34 + ((x - x0) / (x1 - x0 || 1)) * (w - 44);
  const Y = (y: number) => h - 20 - ((y - y0) / (y1 - y0 || 1)) * (h - 30);
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full">
      <polyline fill="none" stroke={color} strokeWidth={1.5} points={ok.map(([x, y]) => `${X(x)},${Y(y)}`).join(" ")} />
      {hline != null && <line x1={34} x2={w - 10} y1={Y(hline)} y2={Y(hline)} stroke="#ef4444" strokeDasharray="3 3" />}
      <text x={2} y={12} fontSize="9" fill="#9ca3af">{yLabel} [{y0.toFixed(1)}…{y1.toFixed(1)}]</text>
      <text x={w - 4} y={h - 4} fontSize="9" fill="#9ca3af" textAnchor="end">{xLabel} [{x0.toFixed(0)}…{x1.toFixed(0)}]</text>
    </svg>
  );
}

const fmt = (s?: Stat, d = 2) => (s?.mean == null ? "—" : `${s.mean.toFixed(d)}${s.ci95 != null ? ` ±${s.ci95.toFixed(d)}` : ""}`);

function WirelessPage() {
  const [f, setF] = useState(140);
  const [n, setN] = useState(64);
  const [steer, setSteer] = useState(20);
  const [lb, setLb] = useState<LB | null>(null);
  const [pat, setPat] = useState<Pat | null>(null);
  const [ris, setRis] = useState<Ris | null>(null);
  const [mob, setMob] = useState<Mob | null>(null);
  const [res, setRes] = useState<Res | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    get<LB>(`/api/phy/linkbudget?f_ghz=${f}&n_elements=${n}`).then(setLb).catch((e) => setErr(String(e)));
  }, [f, n]);
  useEffect(() => {
    get<Pat>(`/api/phy/pattern?n_elements=${Math.min(n, 256)}&steer_deg=${steer}`).then(setPat).catch((e) => setErr(String(e)));
  }, [n, steer]);
  useEffect(() => {
    get<Ris>("/api/phy/ris").then(setRis).catch((e) => setErr(String(e)));
    get<Mob>("/api/phy/mobility?variant=mobility_tracking&seed=0").then(setMob).catch((e) => setErr(String(e)));
    get<Res>("/api/phy/results").then(setRes).catch(() => setRes(null));
  }, []);

  const scale = (v: number) => 20 + v * 2.2;
  return (
    <div className="flex h-full flex-col">
      <PageHeader
        eyebrow="6G-inspired physical layer · software models"
        title="Wireless PHY: THz, MIMO, RIS, Mobility"
        description="All curves are computed by the backend models or read from executed experiment files. Not measurements of real radios."
        actions={<StatusPill tone={err ? "danger" : "success"}>{err ? "API error" : "computed"}</StatusPill>}
      />
      <div className="grid grid-cols-12 gap-3 p-3">
        <Panel title="Link budget" subtitle={`f = ${f} GHz, ${n}-element arrays both ends, 2 GHz bandwidth`} className="col-span-12 xl:col-span-6">
          <div className="mb-2 flex flex-wrap gap-2 text-[11px]">
            {[28, 140, 300, 380].map((x) => (
              <button key={x} onClick={() => setF(x)} className={`data rounded border px-2 py-0.5 ${f === x ? "border-primary text-primary" : "border-border"}`}>{x} GHz</button>
            ))}
            {[1, 16, 64, 256].map((x) => (
              <button key={x} onClick={() => setN(x)} className={`data rounded border px-2 py-0.5 ${n === x ? "border-primary text-primary" : "border-border"}`}>N={x}</button>
            ))}
          </div>
          {lb && (
            <>
              <Line xs={lb.points.map((p) => p.d_m)} ys={lb.points.map((p) => p.snr_db)} yLabel="SNR dB" xLabel="distance m" hline={10.5} />
              <Line xs={lb.points.map((p) => p.d_m)} ys={lb.points.map((p) => p.capacity_bps / 1e9)} yLabel="Shannon capacity Gb/s" xLabel="distance m" color="#22c55e" />
              <div className="data text-[11px] text-foreground-muted">range at SNR ≥ 10.5 dB: {lb.max_range_m.toFixed(1)} m</div>
            </>
          )}
        </Panel>
        <Panel title="Molecular absorption (100–450 GHz)" subtitle="Kokkoniemi et al. 2021 six-line model, 50% RH, 25 °C" className="col-span-12 xl:col-span-6">
          {lb && <Line xs={lb.absorption_spectrum.map((p) => p.f_ghz)} ys={lb.absorption_spectrum.map((p) => Math.log10(Math.max(p.absorption_db_per_km, 1e-3)))} yLabel="log10 dB/km" xLabel="GHz" color="#f5a524" />}
        </Panel>
        <Panel title="ULA radiation pattern" subtitle={pat ? `peak ${pat.peak_gain_db.toFixed(1)} dBi · HPBW ${pat.hpbw_deg.toFixed(2)}°` : ""} className="col-span-12 xl:col-span-6">
          <input type="range" min={-60} max={60} value={steer} onChange={(e) => setSteer(Number(e.target.value))} className="w-full" />
          <div className="data text-[11px] text-foreground-muted">steering {steer}°</div>
          {pat && <Line xs={pat.theta_deg} ys={pat.gain_db} yLabel="gain dBi" xLabel="angle °" color="#a78bfa" />}
        </Panel>
        <Panel title="RIS-assisted blocked link" subtitle="28 GHz, 60 m, 25 dB blockage, 2-bit phases" className="col-span-12 xl:col-span-6">
          {ris && (
            <div className="flex gap-3">
              <table className="data w-1/2 text-[11px]">
                <thead><tr className="text-foreground-subtle"><th className="text-left">N</th><th>no RIS</th><th>random</th><th>optimised</th></tr></thead>
                <tbody>
                  {ris.rows.map((r) => (
                    <tr key={r.elements} className="border-t border-border/50 text-right"><td className="text-left">{r.elements}</td><td>{r.no_ris_db.toFixed(1)}</td><td>{r.random_phase_db.toFixed(1)}</td><td className="text-success">{r.optimised_db.toFixed(1)}</td></tr>
                  ))}
                </tbody>
              </table>
              <svg viewBox="0 0 160 160" className="w-1/2">
                {ris.phases_16x16_rad.flatMap((row, i) =>
                  row.map((p, j) => <rect key={`${i}-${j}`} x={j * 10} y={i * 10} width={10} height={10} fill={`hsl(${(p / (2 * Math.PI)) * 360},70%,50%)`} />),
                )}
              </svg>
            </div>
          )}
          <div className="text-[10.5px] text-foreground-muted">Channel gain in dB; phase map = optimised 16×16 element phases (hue = phase).</div>
        </Panel>
        <Panel title="Mobility & handover" subtitle={mob ? `${mob.handover_stats.handovers} handovers · ${mob.handover_stats.failures} failures · ping-pong ${mob.handover_stats.ping_pong}` : ""} className="col-span-12 xl:col-span-6">
          {mob && (
            <svg viewBox="0 0 420 420" className="w-full max-w-[420px]">
              {mob.aps.map((a) => (
                <g key={a.id}><rect x={scale(a.x) - 4} y={scale(a.y) - 4} width={8} height={8} fill="#4f7cff" /><text x={scale(a.x) + 6} y={scale(a.y) - 6} fontSize="8" fill="#9ca3af">{a.id}</text></g>
              ))}
              <polyline fill="none" stroke="#22c55e" strokeWidth={1} points={mob.timeline.map((p) => `${scale(p.x)},${scale(p.y)}`).join(" ")} />
              {mob.handover_events.map((e, i) => {
                const p = mob.timeline.reduce((a, b) => (Math.abs(b.t - e.t) < Math.abs(a.t - e.t) ? b : a));
                return <circle key={i} cx={scale(p.x)} cy={scale(p.y)} r={4} fill={e.ok ? "#f5a524" : "#ef4444"} />;
              })}
            </svg>
          )}
        </Panel>
        <Panel title="Serving-link SINR (beam tracking, fading, interference)" className="col-span-12 xl:col-span-6">
          {mob && <Line xs={mob.timeline.map((p) => p.t)} ys={mob.timeline.map((p) => p.sinr_db ?? NaN)} yLabel="SINR dB" xLabel="time s" hline={10.5} />}
        </Panel>
        <Panel title="Measured wireless experiments" subtitle={res?.run_info ? `mean ±95% CI over ${res.run_info.seeds.length} seeds × ${res.run_info.messages_per_run} messages` : "run scripts/run_rahyx6g_wireless.py to populate"} className="col-span-12">
          {!res ? (
            <div className="text-[12px] text-foreground-subtle">No wireless results file yet.</div>
          ) : (
            <table className="data w-full text-[11px]">
              <thead><tr className="text-foreground-subtle"><th className="text-left">variant | policy</th><th>e2e recovery</th><th>PDR</th><th>SINR dB</th><th>spectral eff.</th><th>latency ms</th><th>energy mJ</th><th>outage</th><th>beam align</th><th>handovers</th></tr></thead>
              <tbody>
                {Object.entries(res.summary).map(([k, v]) => (
                  <tr key={k} className="border-t border-border/50 text-right">
                    <td className="text-left">{k}</td><td>{fmt(v.e2e)}</td><td>{fmt(v.pdr, 3)}</td><td>{fmt(v.mean_sinr_db, 1)}</td><td>{fmt(v.spectral_eff_bps_hz, 2)}</td>
                    <td>{fmt(v.latency_ms, 0)}</td><td>{fmt(v.energy_mj, 1)}</td><td>{fmt(v.outage_frac, 3)}</td><td>{fmt(v.beam_alignment, 2)}</td><td>{fmt(v.handovers, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>
      </div>
    </div>
  );
}
