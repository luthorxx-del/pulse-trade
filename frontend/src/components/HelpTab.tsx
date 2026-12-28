export function HelpTab() {
  const items = [
    {
      title: "Demo & Real Balance Cards",
      text: "The app always starts in DEMO mode. REAL mode stays locked until the Phase 6 forward-test check (500+ signals clearly above break-even) passes.",
    },
    {
      title: "Signal Trading vs Auto Trading",
      text: "Independent switches. Signal trading lets you tap any market to evaluate your rules and log the signal. Auto trading unlocks in Phase 4.",
    },
    {
      title: "My Setup (Pairs, Indicators, Candle Rules)",
      text: "Select at least one indicator or candle rule. Nothing selected means NO TRADE. If selected rules disagree, PulseTrade does not trade.",
    },
    {
      title: "Stake Mode & Safety Limits",
      text: "Fixed, Martingale, or Anti-Martingale (up to 11 custom steps). Stop loss and stop win are in account currency (0 = off in Demo only). Default safety caps: 1 open trade, pause after 3 losses, 15 trades/day.",
    },
    {
      title: "Presets Labelled 'untested'",
      text: "Candle presets are never labelled 'best' unless this app's own logged results support it.",
    },
  ];

  return (
    <>
      <div className="card">
        <strong>How PulseTrade Works</strong>
        <div className="muted" style={{ marginTop: 4 }}>
          Signals evaluate closed candles only. No data or win rates are ever invented.
        </div>
      </div>
      {items.map((item) => (
        <div key={item.title} className="card">
          <div style={{ fontWeight: 600, marginBottom: 4 }}>{item.title}</div>
          <div className="muted" style={{ lineHeight: 1.5 }}>
            {item.text}
          </div>
        </div>
      ))}
    </>
  );
}
