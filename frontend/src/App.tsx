import { useCallback, useEffect, useState } from "react";
import { Activity, HelpCircle, Home, User, Volume2, VolumeX } from "lucide-react";
import { getMarkets, getPresets, getSignals, getStatus } from "./api";
import { CandleRulesSheet } from "./components/CandleRulesSheet";
import { HelpTab } from "./components/HelpTab";
import { HomeTab } from "./components/HomeTab";
import { IndicatorsSheet } from "./components/IndicatorsSheet";
import { PairsSheet } from "./components/PairsSheet";
import { ProfileTab } from "./components/ProfileTab";
import { SignalsTab } from "./components/SignalsTab";
import type {
  BrokerStatus,
  CandlePreset,
  CombineMode,
  LoggedSignal,
  MarketItem,
  SelectedIndicator,
  SelectedSequence,
  TabKey,
} from "./types";

const INITIAL_STATUS: BrokerStatus = {
  connected: false,
  account_mode: "DEMO",
  balance: null,
  error: null,
};

export function App() {
  const [tab, setTab] = useState<TabKey>("home");
  const [soundOn, setSoundOn] = useState(true);
  const [clock, setClock] = useState(() => new Date().toLocaleTimeString());

  const [status, setStatus] = useState<BrokerStatus>(INITIAL_STATUS);
  const [markets, setMarkets] = useState<MarketItem[]>([]);
  const [marketsLoading, setMarketsLoading] = useState(true);
  const [marketsError, setMarketsError] = useState<string | null>(null);
  const [presets, setPresets] = useState<CandlePreset[]>([]);
  const [signals, setSignals] = useState<LoggedSignal[]>([]);

  // Mode switches (Section 5A)
  const [signalTrading, setSignalTrading] = useState(true);
  const [autoTrading, setAutoTrading] = useState(false);

  // Setup state (Section 5C)
  const [candlePeriod, setCandlePeriod] = useState(60);
  const [selectedPairs, setSelectedPairs] = useState<string[]>([]);
  const [indicators, setIndicators] = useState<SelectedIndicator[]>([]);
  const [sequences, setSequences] = useState<SelectedSequence[]>([]);
  const [patterns, setPatterns] = useState<string[]>([]);
  const [combineMode, setCombineMode] = useState<CombineMode>("AND");

  const [openSheet, setOpenSheet] = useState<"pairs" | "indicators" | "candles" | null>(null);

  const loadSignals = useCallback(async () => {
    try {
      const res = await getSignals(50);
      setSignals(res.signals);
    } catch {
      // Backend might be offline during initial load
    }
  }, []);

  const refreshAll = useCallback(async () => {
    try {
      const st = await getStatus();
      setStatus(st);
    } catch (e) {
      setStatus({
        connected: false,
        account_mode: "DEMO",
        balance: null,
        error: e instanceof Error ? e.message : "Backend offline",
      });
    }

    setMarketsLoading(true);
    setMarketsError(null);
    try {
      const m = await getMarkets();
      setMarkets(m.markets);
    } catch (e) {
      setMarketsError(e instanceof Error ? e.message : "Failed to load markets");
    } finally {
      setMarketsLoading(false);
    }

    try {
      const p = await getPresets();
      setPresets(p.presets);
    } catch {
      // Ignore if offline
    }

    await loadSignals();
  }, [loadSignals]);

  useEffect(() => {
    refreshAll();
    const t = setInterval(() => setClock(new Date().toLocaleTimeString()), 1000);
    return () => clearInterval(t);
  }, [refreshAll]);

  const handleToggleAuto = () => {
    if (!autoTrading) {
      const ok = window.confirm(
        "Enable Auto trading? (In Phase 3 this is preview only; live Demo orders unlock in Phase 4.)"
      );
      if (!ok) return;
    }
    setAutoTrading(!autoTrading);
  };

  return (
    <div className="app-shell">
      <header className="top-bar">
        <div className="brand">
          <div className="brand-mark">PT</div>
          <span>PulseTrade</span>
        </div>

        <div className="top-actions">
          <span className={`status-pill ${status.connected ? "live" : ""}`}>
            <span className={`status-dot ${status.connected ? "live" : ""}`} />
            {status.connected ? "Live" : "Offline"} · {clock}
          </span>
          <button
            className="icon-btn"
            onClick={() => setSoundOn(!soundOn)}
            aria-label="Toggle sound"
          >
            {soundOn ? <Volume2 size={16} /> : <VolumeX size={16} />}
          </button>
        </div>
      </header>

      <main className="content">
        {!status.connected && status.error && (
          <div className="notice notice-warn">
            Disconnected from backend: {status.error}. Make sure uvicorn is running on port 8000.
          </div>
        )}

        {tab === "home" && (
          <HomeTab
            status={status}
            accountMode="DEMO"
            signalTrading={signalTrading}
            autoTrading={autoTrading}
            onToggleSignalTrading={() => setSignalTrading(!signalTrading)}
            onToggleAutoTrading={handleToggleAuto}
            candlePeriod={candlePeriod}
            onChangeCandlePeriod={setCandlePeriod}
            selectedPairs={selectedPairs}
            markets={markets}
            indicators={indicators}
            sequences={sequences}
            patterns={patterns}
            combineMode={combineMode}
            onOpenPairs={() => setOpenSheet("pairs")}
            onOpenIndicators={() => setOpenSheet("indicators")}
            onOpenCandles={() => setOpenSheet("candles")}
          />
        )}

        {tab === "signals" && (
          <SignalsTab
            markets={markets}
            loading={marketsLoading}
            error={marketsError}
            signalTrading={signalTrading}
            candlePeriod={candlePeriod}
            indicators={indicators}
            sequences={sequences}
            patterns={patterns}
            combineMode={combineMode}
            onSignalLogged={loadSignals}
          />
        )}

        {tab === "help" && <HelpTab />}

        {tab === "profile" && (
          <ProfileTab status={status} signals={signals} onRefresh={refreshAll} />
        )}
      </main>

      <nav className="bottom-nav">
        <button className={`nav-item ${tab === "home" ? "active" : ""}`} onClick={() => setTab("home")}>
          <Home size={20} />
          <span>Home</span>
        </button>
        <button
          className={`nav-item ${tab === "signals" ? "active" : ""}`}
          onClick={() => setTab("signals")}
        >
          <Activity size={20} />
          <span>Signals</span>
        </button>
        <button className={`nav-item ${tab === "help" ? "active" : ""}`} onClick={() => setTab("help")}>
          <HelpCircle size={20} />
          <span>Help</span>
        </button>
        <button
          className={`nav-item ${tab === "profile" ? "active" : ""}`}
          onClick={() => setTab("profile")}
        >
          <User size={20} />
          <span>Profile</span>
        </button>
      </nav>

      {openSheet === "pairs" && (
        <PairsSheet
          markets={markets}
          selected={selectedPairs}
          onSave={(pairs) => {
            setSelectedPairs(pairs);
            setOpenSheet(null);
          }}
          onClose={() => setOpenSheet(null)}
        />
      )}

      {openSheet === "indicators" && (
        <IndicatorsSheet
          selected={indicators}
          onSave={(items) => {
            setIndicators(items);
            setOpenSheet(null);
          }}
          onClose={() => setOpenSheet(null)}
        />
      )}

      {openSheet === "candles" && (
        <CandleRulesSheet
          presets={presets}
          sequences={sequences}
          patterns={patterns}
          combineMode={combineMode}
          onSave={(data) => {
            setSequences(data.sequences);
            setPatterns(data.patterns);
            setCombineMode(data.combineMode);
            setOpenSheet(null);
          }}
          onClose={() => setOpenSheet(null)}
        />
      )}
    </div>
  );
}
