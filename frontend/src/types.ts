export type TabKey = "home" | "signals" | "help" | "profile";
export type AccountMode = "DEMO" | "REAL";
export type StakeMode = "fixed" | "martingale" | "anti_martingale";
export type CombineMode = "AND" | "OR";

export interface BrokerStatus {
  connected: boolean;
  account_mode: string;
  balance: number | null;
  error: string | null;
}

export interface MarketItem {
  symbol: string;
  name: string;
  is_otc: boolean;
  payout: number | null;
  is_open: boolean;
}

export interface CandlePreset {
  id: string;
  sequence: string;
  direction: "CALL" | "PUT";
  timeframe: string;
  body_filter: string;
  mirror: boolean;
  label: string;
}

export interface SelectedIndicator {
  id: string;
  name: string;
  rule: number;
  withTrend: boolean;
  params: Record<string, number>;
}

export interface SelectedSequence {
  id: string;
  sequence: string;
  direction: "CALL" | "PUT";
  timeframe: string;
  body_filter: string;
  mirror: boolean;
  label?: string;
}

export interface SignalResponse {
  id: number | null;
  asset: string;
  period: number;
  candle_time: number;
  direction: "CALL" | "PUT" | null;
  matched_rules: string[];
  total_rules: number;
  reason: string;
  expiry: number | null;
}

export interface LoggedSignal {
  id: number;
  asset: string;
  candle_time: number;
  period: number;
  direction: "CALL" | "PUT" | null;
  matched_rules: string[];
  total_rules: number;
  reason: string;
  expiry: number | null;
  payout: number | null;
  outcome: string;
  created_at: string;
}

export const INDICATOR_CATALOG = [
  { id: "ac", name: "Accelerator Oscillator", rules: 5, category: "Oscillator" },
  { id: "adx", name: "ADX", rules: 5, category: "Trend" },
  { id: "alligator", name: "Alligator", rules: 5, category: "Trend" },
  { id: "aroon", name: "Aroon", rules: 4, category: "Trend" },
  { id: "atr", name: "ATR", rules: 4, category: "Volatility Filter" },
  { id: "ao", name: "Awesome Oscillator", rules: 5, category: "Oscillator" },
  { id: "bears_power", name: "Bears Power", rules: 4, category: "Oscillator" },
  { id: "bb", name: "Bollinger Bands", rules: 6, category: "Volatility" },
  { id: "cci", name: "CCI", rules: 6, category: "Oscillator" },
  { id: "ema", name: "EMA", rules: 12, category: "Moving Average" },
  { id: "sma", name: "SMA", rules: 12, category: "Moving Average" },
  { id: "macd", name: "MACD", rules: 7, category: "Trend" },
  { id: "psar", name: "Parabolic SAR", rules: 6, category: "Trend" },
  { id: "rsi", name: "RSI", rules: 8, category: "Oscillator" },
  { id: "stoch", name: "Stochastic", rules: 8, category: "Oscillator" },
] as const;

export const CANDLE_PATTERNS = [
  {
    id: "shrinking_momentum",
    name: "Shrinking Momentum",
    summary: "3–4 same-color candles with progressively smaller bodies.",
    entry: "SELL after shrinking green candles; BUY after shrinking red candles.",
  },
  {
    id: "marubozu_moderate",
    name: "Marubozu (Moderate 1.0–1.5× ATR)",
    summary: "Body ≥ 90% of range breaking prior 10-candle high/low with trend.",
    entry: "Follow breakout direction when aligned with EMA 50 trend.",
  },
  {
    id: "marubozu_extreme",
    name: "Marubozu (Extreme ≥ 2× ATR)",
    summary: "Oversized full-body candle indicating exhaustion.",
    entry: "Fade green spike (SELL) or fade red spike (BUY).",
  },
  {
    id: "engulfing",
    name: "Engulfing at a Level",
    summary: "Body covers prior opposite body within 0.25× ATR of 20-bar high/low.",
    entry: "Bearish engulfing at resistance → SELL; bullish at support → BUY.",
  },
  {
    id: "false_breakout",
    name: "False Breakout",
    summary: "Wick sweeps prior 10-candle high/low and closes back inside range.",
    entry: "Sweep above high → SELL; sweep below low → BUY.",
  },
  {
    id: "tweezer",
    name: "Tweezer Top & Bottom",
    summary: "Adjacent opposite candles with matching high or low (within 0.05× ATR).",
    entry: "Green + Red matching high → SELL; Red + Green matching low → BUY.",
  },
] as const;
