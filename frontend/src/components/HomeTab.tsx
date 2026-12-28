import { useEffect, useState } from "react";
import { ChevronRight, Lock, Minus, Plus, Square } from "lucide-react";
import type {
  AccountMode,
  BrokerStatus,
  CombineMode,
  MarketItem,
  SelectedIndicator,
  SelectedSequence,
  StakeMode,
} from "../types";

interface Props {
  status: BrokerStatus;
  accountMode: AccountMode;
  signalTrading: boolean;
  autoTrading: boolean;
  onToggleSignalTrading: () => void;
  onToggleAutoTrading: () => void;
  candlePeriod: number;
  onChangeCandlePeriod: (p: number) => void;
  selectedPairs: string[];
  markets: MarketItem[];
  indicators: SelectedIndicator[];
  sequences: SelectedSequence[];
  patterns: string[];
  combineMode: CombineMode;
  onOpenPairs: () => void;
  onOpenIndicators: () => void;
  onOpenCandles: () => void;
}

const EXPIRIES = [5, 10, 15, 30, 60, 120, 180, 300, 600, 900];

export function HomeTab({
  status,
  accountMode,
  signalTrading,
  autoTrading,
  onToggleSignalTrading,
  onToggleAutoTrading,
  candlePeriod,
  onChangeCandlePeriod,
  selectedPairs,
  markets,
  indicators,
  sequences,
  patterns,
  combineMode,
  onOpenPairs,
  onOpenIndicators,
  onOpenCandles,
}: Props) {
  const [stakeMode, setStakeMode] = useState<StakeMode>("fixed");
  const [expiryIdx, setExpiryIdx] = useState(4); // 60s
  const [amount, setAmount] = useState("1");
  const [steps, setSteps] = useState<string[]>(["1", "2", "4"]);
  const [stopLoss, setStopLoss] = useState("0");
  const [stopWin, setStopWin] = useState("0");
  const [running, setRunning] = useState(false);
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (!running) {
      setElapsed(0);
      return;
    }
    const id = setInterval(() => setElapsed((e) => e + 1), 1000);
    return () => clearInterval(id);
  }, [running]);

  const expiry = EXPIRIES[expiryIdx];
  const fmtExpiry = (s: number) => {
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return `${String(0).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
  };
  const fmtTimer = (s: number) => {
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
  };

  const realPairsCount = markets.filter((m) => !m.is_otc && selectedPairs.includes(m.symbol)).length;
  const otcPairsCount = markets.filter((m) => m.is_otc && selectedPairs.includes(m.symbol)).length;
  const totalStepCost = steps.reduce((acc, s) => acc + (parseFloat(s) || 0), 0);

  return (
    <>
      <div className="grid-2">
        <div className={`account-card ${accountMode === "DEMO" ? "active" : ""}`}>
          <div className="label" style={{ color: "var(--up)" }}>
            ● DEMO
          </div>
          <div className="balance-val">
            {status.balance !== null ? `$${status.balance.toFixed(2)}` : "—"}
          </div>
          <div className="muted">Practice mode</div>
        </div>
        <div className="account-card locked">
          <div className="label" style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <Lock size={11} /> REAL
          </div>
          <div className="balance-val" style={{ color: "var(--muted)" }}>
            Locked
          </div>
          <div className="muted">Unlocks in Phase 6</div>
        </div>
      </div>

      <div className="switch-row">
        <button
          className={`toggle ${signalTrading ? "on" : ""}`}
          onClick={onToggleSignalTrading}
        >
          <span>Signal trading</span>
          <span>{signalTrading ? "ON" : "OFF"}</span>
        </button>
        <button
          className={`toggle ${autoTrading ? "on" : ""}`}
          onClick={onToggleAutoTrading}
        >
          <span>Auto trading</span>
          <span>{autoTrading ? "ON" : "OFF"}</span>
        </button>
      </div>

      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="row">
          <span className="label">My setup</span>
          <select
            className="select"
            style={{ width: 132, minHeight: 34, fontSize: 12 }}
            value={candlePeriod}
            onChange={(e) => onChangeCandlePeriod(Number(e.target.value))}
            disabled={running}
          >
            <option value={15}>Candles · S15</option>
            <option value={30}>Candles · S30</option>
            <option value={60}>Candles · M1</option>
            <option value={180}>Candles · M3</option>
            <option value={300}>Candles · M5</option>
          </select>
        </div>

        <button className="setup-row" onClick={onOpenPairs} disabled={running}>
          <div>
            <div style={{ fontWeight: 600, fontSize: 13 }}>
              Pairs (REAL: {realPairsCount} · OTC: {otcPairsCount})
            </div>
            <div className="muted">
              {selectedPairs.length === 0
                ? "No pairs selected"
                : selectedPairs.slice(0, 3).join(", ") +
                  (selectedPairs.length > 3 ? ` +${selectedPairs.length - 3}` : "")}
            </div>
          </div>
          <ChevronRight size={16} color="#8C9AB0" />
        </button>

        <button className="setup-row" onClick={onOpenIndicators} disabled={running}>
          <div>
            <div style={{ fontWeight: 600, fontSize: 13 }}>
              Indicators ({indicators.length})
            </div>
            <div className="muted">
              {indicators.length === 0
                ? "No indicators set"
                : indicators.map((i) => `${i.name} #${i.rule}`).join(", ")}
            </div>
          </div>
          <ChevronRight size={16} color="#8C9AB0" />
        </button>

        <button className="setup-row" onClick={onOpenCandles} disabled={running}>
          <div>
            <div style={{ fontWeight: 600, fontSize: 13 }}>
              Candle rules ({sequences.length + patterns.length}) · {combineMode}
            </div>
            <div className="muted">
              {sequences.length + patterns.length === 0
                ? "No candle rules selected"
                : `${sequences.length} combos, ${patterns.length} patterns`}
            </div>
          </div>
          <ChevronRight size={16} color="#8C9AB0" />
        </button>

        <div className="segmented">
          <button
            className={stakeMode === "fixed" ? "active" : ""}
            onClick={() => setStakeMode("fixed")}
            disabled={running}
          >
            Fixed
          </button>
          <button
            className={stakeMode === "martingale" ? "active" : ""}
            onClick={() => setStakeMode("martingale")}
            disabled={running}
          >
            Martingale
          </button>
          <button
            className={stakeMode === "anti_martingale" ? "active" : ""}
            onClick={() => setStakeMode("anti_martingale")}
            disabled={running}
          >
            Anti-Martingale
          </button>
        </div>

        <div className="grid-2">
          <div>
            <div className="row" style={{ marginBottom: 4 }}>
              <span className="muted">Time</span>
              <span className="muted" style={{ color: "var(--accent)" }}>
                {expiry < 60 ? `S${expiry}` : `M${expiry / 60}`}
              </span>
            </div>
            <div className="row" style={{ background: "var(--bg)", border: "1px solid var(--border)", borderRadius: 10, padding: "0 6px", minHeight: 44 }}>
              <button
                className="icon-btn"
                style={{ minWidth: 32, minHeight: 32 }}
                onClick={() => setExpiryIdx((i) => Math.max(0, i - 1))}
                disabled={running}
              >
                <Minus size={14} />
              </button>
              <strong style={{ fontSize: 14 }}>{fmtExpiry(expiry)}</strong>
              <button
                className="icon-btn"
                style={{ minWidth: 32, minHeight: 32 }}
                onClick={() => setExpiryIdx((i) => Math.min(EXPIRIES.length - 1, i + 1))}
                disabled={running}
              >
                <Plus size={14} />
              </button>
            </div>
          </div>
          <div>
            <div className="row" style={{ marginBottom: 4 }}>
              <span className="muted">Amount</span>
              <span className="muted">$1–$20,000</span>
            </div>
            <input
              type="number"
              className="input"
              min={1}
              max={20000}
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              disabled={running}
            />
          </div>
        </div>

        {expiry < 60 && (
          <div className="notice">
            Under 1m expiry: OTC pairs only (regular pairs require 1m+).
          </div>
        )}

        {stakeMode !== "fixed" && (
          <div className="card" style={{ background: "var(--bg)", padding: 10 }}>
            <div className="muted" style={{ marginBottom: 8 }}>
              {stakeMode === "martingale"
                ? "Next step after a loss, resets to #1 after a win."
                : "Next step after a win, resets to #1 after a loss."}
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 6 }}>
              {steps.map((val, idx) => (
                <div key={idx}>
                  <span className="muted" style={{ fontSize: 10 }}>
                    #{idx + 1}
                  </span>
                  <input
                    type="number"
                    className="input"
                    style={{ minHeight: 36, fontSize: 13, padding: "0 8px" }}
                    value={val}
                    onChange={(e) =>
                      setSteps(steps.map((s, i) => (i === idx ? e.target.value : s)))
                    }
                    disabled={running}
                  />
                </div>
              ))}
            </div>
            <div className="row" style={{ marginTop: 8 }}>
              <span className="muted">
                Max cost: <strong>${totalStepCost.toFixed(2)}</strong>
              </span>
              {steps.length < 11 && (
                <button
                  className="btn btn-ghost"
                  style={{ minHeight: 32, padding: "0 10px", fontSize: 12 }}
                  onClick={() => setSteps([...steps, "1"])}
                  disabled={running}
                >
                  + Step ({steps.length}/11)
                </button>
              )}
            </div>
          </div>
        )}

        <div className="grid-2">
          <div>
            <div className="muted" style={{ marginBottom: 4 }}>
              Stop Loss (USD, 0=off)
            </div>
            <input
              type="number"
              className="input"
              min={0}
              value={stopLoss}
              onChange={(e) => setStopLoss(e.target.value)}
              disabled={running}
            />
          </div>
          <div>
            <div className="muted" style={{ marginBottom: 4 }}>
              Stop Win (USD, 0=off)
            </div>
            <input
              type="number"
              className="input"
              min={0}
              value={stopWin}
              onChange={(e) => setStopWin(e.target.value)}
              disabled={running}
            />
          </div>
        </div>

        {!running ? (
          <button
            className="btn btn-up btn-full"
            onClick={() => setRunning(true)}
            disabled={!status.connected}
          >
            Start Demo Preview Session (Phase 3)
          </button>
        ) : (
          <div className="card" style={{ background: "var(--bg)", textAlign: "center" }}>
            <div className="row">
              <span className="badge badge-up">● LIVE BOT (PREVIEW)</span>
              <span className="badge badge-muted">$0.00</span>
            </div>
            <div className="timer-ring">
              <div style={{ fontSize: 28, fontWeight: 700 }}>{fmtTimer(elapsed)}</div>
              <div className="muted" style={{ color: "var(--up)" }}>
                Watching market...
              </div>
            </div>
            <div className="muted" style={{ marginBottom: 10 }}>
              DEMO · W:0 L:0 T:0 · ${Number(amount || 1).toFixed(2)}
            </div>
            <div className="notice" style={{ marginBottom: 10 }}>
              Average wait: Not enough data (need 20 logged signals)
            </div>
            <button className="btn btn-danger btn-full" onClick={() => setRunning(false)}>
              <Square size={14} fill="#fff" /> Stop
            </button>
            <div className="muted" style={{ marginTop: 12 }}>
              No trades yet (auto-execution unlocks in Phase 4)
            </div>
          </div>
        )}
      </div>
    </>
  );
}
