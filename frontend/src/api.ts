import type {
  BrokerStatus,
  CandlePreset,
  LoggedSignal,
  MarketItem,
  SelectedIndicator,
  SelectedSequence,
  SignalResponse,
} from "./types";

const BASE = "/api";

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${url}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export function getStatus(): Promise<BrokerStatus> {
  return fetchJson<BrokerStatus>("/status");
}

export function getMarkets(): Promise<{ count: number; markets: MarketItem[] }> {
  return fetchJson<{ count: number; markets: MarketItem[] }>("/markets");
}

export function getPresets(): Promise<{ presets: CandlePreset[] }> {
  return fetchJson<{ presets: CandlePreset[] }>("/presets");
}

export function getSignals(limit = 50): Promise<{ count: number; signals: LoggedSignal[] }> {
  return fetchJson<{ count: number; signals: LoggedSignal[] }>(`/signals?limit=${limit}`);
}

export function evaluateSignal(
  asset: string,
  payload: {
    period: number;
    offset?: number;
    expiry: number;
    indicator_rules: SelectedIndicator[];
    candle_sequences: SelectedSequence[];
    candle_patterns: string[];
    combine_mode: "AND" | "OR";
  }
): Promise<SignalResponse> {
  return fetchJson<SignalResponse>(`/signals/${encodeURIComponent(asset)}`, {
    method: "POST",
    body: JSON.stringify({
      period: payload.period,
      offset: payload.offset ?? 3600,
      expiry: payload.expiry,
      indicator_rules: payload.indicator_rules.map((i) => ({
        indicator: i.id,
        rule: i.rule,
        params: i.params,
        with_trend: i.withTrend,
      })),
      candle_sequences: payload.candle_sequences.map((s) => ({
        id: s.id,
        sequence: s.sequence,
        direction: s.direction,
        timeframe: s.timeframe,
        body_filter: s.body_filter,
        mirror: s.mirror,
      })),
      candle_patterns: payload.candle_patterns,
      combine_mode: payload.combine_mode,
      log_result: true,
    }),
  });
}
