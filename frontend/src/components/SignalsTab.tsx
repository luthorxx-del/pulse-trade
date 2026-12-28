import { useMemo, useState } from "react";
import { ChevronRight, Search, X } from "lucide-react";
import { evaluateSignal } from "../api";
import type {
  CombineMode,
  MarketItem,
  SelectedIndicator,
  SelectedSequence,
  SignalResponse,
} from "../types";

interface Props {
  markets: MarketItem[];
  loading: boolean;
  error: string | null;
  signalTrading: boolean;
  candlePeriod: number;
  indicators: SelectedIndicator[];
  sequences: SelectedSequence[];
  patterns: string[];
  combineMode: CombineMode;
  onSignalLogged: () => void;
}

export function SignalsTab({
  markets,
  loading,
  error,
  signalTrading,
  candlePeriod,
  indicators,
  sequences,
  patterns,
  combineMode,
  onSignalLogged,
}: Props) {
  const [segment, setSegment] = useState<"OTC" | "REAL">("OTC");
  const [search, setSearch] = useState("");
  const [activeMarket, setActiveMarket] = useState<MarketItem | null>(null);
  const [evalLoading, setEvalLoading] = useState(false);
  const [evalError, setEvalError] = useState<string | null>(null);
  const [signal, setSignal] = useState<SignalResponse | null>(null);

  const filtered = useMemo(() => {
    return markets
      .filter((m) => (segment === "OTC" ? m.is_otc : !m.is_otc))
      .filter((m) =>
        `${m.symbol} ${m.name}`.toLowerCase().includes(search.trim().toLowerCase())
      )
      .sort((a, b) => (b.payout ?? 0) - (a.payout ?? 0));
  }, [markets, segment, search]);

  const inspectMarket = async (m: MarketItem) => {
    setActiveMarket(m);
    setSignal(null);
    setEvalError(null);
    if (!signalTrading) return;
    setEvalLoading(true);
    try {
      const res = await evaluateSignal(m.symbol, {
        period: candlePeriod,
        expiry: candlePeriod,
        indicator_rules: indicators,
        candle_sequences: sequences,
        candle_patterns: patterns,
        combine_mode: combineMode,
      });
      setSignal(res);
      onSignalLogged();
    } catch (e) {
      setEvalError(e instanceof Error ? e.message : "Failed to evaluate signal");
    } finally {
      setEvalLoading(false);
    }
  };

  if (!signalTrading) {
    return (
      <div className="card" style={{ textAlign: "center", padding: 28 }}>
        <strong>Signal trading is OFF</strong>
        <div className="muted" style={{ marginTop: 6 }}>
          Turn on the Signal trading switch on Home to evaluate markets.
        </div>
      </div>
    );
  }

  return (
    <>
      <div className="segmented">
        <button className={segment === "OTC" ? "active" : ""} onClick={() => setSegment("OTC")}>
          OTC
        </button>
        <button className={segment === "REAL" ? "active" : ""} onClick={() => setSegment("REAL")}>
          Forex / Real
        </button>
      </div>

      <div style={{ position: "relative" }}>
        <Search size={16} color="#8C9AB0" style={{ position: "absolute", left: 12, top: 14 }} />
        <input
          className="input"
          style={{ paddingLeft: 36 }}
          placeholder="Search market..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {loading && <div className="card muted">Loading live markets...</div>}
      {error && <div className="notice notice-warn">Error: {error}</div>}
      {!loading && !error && filtered.length === 0 && (
        <div className="card muted" style={{ textAlign: "center" }}>
          No markets found.
        </div>
      )}

      {filtered.map((m) => {
        const p = m.payout ?? 0;
        const pColor = p >= 80 ? "var(--up)" : p >= 65 ? "var(--warn)" : "var(--down)";
        return (
          <button
            key={m.symbol}
            className="setup-row"
            onClick={() => inspectMarket(m)}
          >
            <div>
              <div style={{ fontWeight: 600, fontSize: 14 }}>{m.name}</div>
              <div className="muted">{m.symbol}</div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <strong style={{ color: pColor }}>{p}%</strong>
              <ChevronRight size={16} color="#8C9AB0" />
            </div>
          </button>
        );
      })}

      {activeMarket && (
        <div className="sheet-backdrop" onClick={() => setActiveMarket(null)}>
          <div className="sheet" onClick={(e) => e.stopPropagation()}>
            <div className="sheet-header">
              <strong>
                {activeMarket.name} · {activeMarket.payout ?? 0}%
              </strong>
              <button className="icon-btn" onClick={() => setActiveMarket(null)}>
                <X size={18} />
              </button>
            </div>
            <div className="sheet-body" style={{ textAlign: "center", padding: 24 }}>
              {evalLoading && <div className="muted">Evaluating closed candles...</div>}
              {evalError && <div className="notice notice-warn">{evalError}</div>}
              {!evalLoading && !evalError && signal && (
                <>
                  {signal.direction === "CALL" && (
                    <div style={{ fontSize: 32, fontWeight: 700, color: "var(--up)" }}>
                      ▲ CALL
                    </div>
                  )}
                  {signal.direction === "PUT" && (
                    <div style={{ fontSize: 32, fontWeight: 700, color: "var(--down)" }}>
                      ▼ PUT
                    </div>
                  )}
                  {signal.direction === null && (
                    <div style={{ fontSize: 26, fontWeight: 700, color: "var(--muted)" }}>
                      NO TRADE
                    </div>
                  )}
                  <div className="muted">
                    Rules matched: {signal.matched_rules.length} of {signal.total_rules}
                  </div>
                  <div className="card" style={{ textAlign: "left", marginTop: 8 }}>
                    <div style={{ fontSize: 13 }}>{signal.reason}</div>
                    {signal.matched_rules.length > 0 && (
                      <div className="muted" style={{ marginTop: 6 }}>
                        {signal.matched_rules.join(", ")}
                      </div>
                    )}
                  </div>
                  <button className="btn btn-primary btn-full" disabled>
                    Place demo trade (unlocks in Phase 4)
                  </button>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
