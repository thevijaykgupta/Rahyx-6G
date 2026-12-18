const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8001";

export interface SimNode {
  id: string;
  role: string;
  energy_spent_mj: number;
  trust_est: number;
  evidence: number;
  flagged: boolean;
  down: (number | null)[][];
}

export interface SimDecision {
  t: number;
  msg: number;
  policy: string;
  route: string[] | null;
  retransmit: boolean;
  packet_size: number;
  fec_k: number;
  max_rounds: number;
  p_success_est?: number;
  flag?: string | null;
  reason?: string;
  route_changed?: boolean;
}

export interface SimRun {
  source: string;
  scenario: string;
  policy: string;
  seed: number;
  nodes: SimNode[];
  links: { u: string; v: string; true_expected_loss: number; tx: number; lost: number; corrupt: number; congestion_drop: number }[];
  messages: { msg_id: number; delivered: boolean; latency_s: number | null; pdr: number; route: string[] | null; retransmissions: number; overhead_ratio: number }[];
  decisions: SimDecision[];
  detection: { tp: number; fp: number; fn: number; precision: number | null; recall: number | null };
  recovery_time_s: number | null;
  kpi: { delivery_rate: number; pdr: number; mean_latency_s: number | null; mean_overhead_ratio: number; energy_mj_per_msg: number; retransmissions: number };
}

type Stat = { mean: number | null; ci95: number | null; n: number };
export interface SimResults {
  source: string;
  summary: Record<string, Record<string, Stat>>;
  config?: Record<string, unknown>;
  redundancy?: Record<string, Record<string, Stat>>;
  stego_gateway?: Record<string, number | string>;
  predictor?: Record<string, unknown>;
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const error = await response.text();
    throw new Error(error || "API request failed");
  }
  return response.json();
}

export const api = {
  simRun: async (scenario: string, policy: string, seed: number, messages = 12): Promise<SimRun> => {
    const q = new URLSearchParams({ scenario, policy, seed: String(seed), messages: String(messages) });
    const res = await fetch(`${API_BASE}/api/sim/run?${q}`);
    return handleResponse<SimRun>(res);
  },

  simResults: async (): Promise<SimResults> => {
    const res = await fetch(`${API_BASE}/api/sim/results`);
    return handleResponse<SimResults>(res);
  }
};