import type { BrokerStatus, LoggedSignal } from "../types";

interface Props {
  status: BrokerStatus;
  signals: LoggedSignal[];
  onRefresh: () => void;
}

export function ProfileTab({ status, signals, onRefresh }: Props) {
  return (
    <>
      <div className="card">
        <div className="row">
          <strong>Account & Connection</strong>
          <button
            className="btn btn-ghost"
            style={{ minHeight: 32, padding: "0 10px", fontSize: 12 }}
            onClick={onRefresh}
          >
            Refresh
          </button>
        </div>
        <div style={{ marginTop: 10, display: "flex", flexDirection: "column", gap: 6 }}>
          <div className="row">
            <span className="muted">Broker status</span>
            <span className={`badge ${status.connected ? "badge-up" : "badge-down"}`}>
              {status.connected ? "Connected" : "Disconnected"}
            </span>
          </div>
          <div className="row">
            <span className="muted">Account mode</span>
            <strong>{status.account_mode}</strong>
          </div>
          <div className="row">
            <span className="muted">SSID storage</span>
            <span className="muted">Backend .env only (never sent to UI)</span>
          </div>
        </div>
      </div>

      <div className="card">
        <div style={{ fontWeight: 600, marginBottom: 8 }}>Safety Defaults</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <div className="row">
            <span className="muted">Max open trades</span>
            <strong>1</strong>
          </div>
          <div className="row">
            <span className="muted">Consecutive losses pause</span>
            <strong>3 (30 min)</strong>
          </div>
          <div className="row">
            <span className="muted">Max trades per day</span>
            <strong>15</strong>
          </div>
          <div className="row">
            <span className="muted">Min payout</span>
            <strong>80%</strong>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="row" style={{ marginBottom: 8 }}>
          <strong>Logged Signals ({signals.length})</strong>
          <span className="muted">Phase 2–3 log</span>
        </div>
        {signals.length === 0 ? (
          <div className="muted" style={{ textAlign: "center", padding: 12 }}>
            No signals logged yet. Tap a market on the Signals tab.
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {signals.map((s) => (
              <div
                key={s.id}
                style={{
                  padding: 10,
                  borderRadius: 10,
                  background: "var(--bg)",
                  border: "1px solid var(--border)",
                }}
              >
                <div className="row">
                  <strong style={{ fontSize: 13 }}>{s.asset}</strong>
                  <span
                    className={`badge ${
                      s.direction === "CALL"
                        ? "badge-up"
                        : s.direction === "PUT"
                        ? "badge-down"
                        : "badge-muted"
                    }`}
                  >
                    {s.direction === "CALL"
                      ? "▲ CALL"
                      : s.direction === "PUT"
                      ? "▼ PUT"
                      : "NO TRADE"}
                  </span>
                </div>
                <div className="muted" style={{ marginTop: 4 }}>
                  {s.reason} · {s.period}s
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
