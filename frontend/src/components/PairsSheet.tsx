import { useMemo, useState } from "react";
import { Search, X } from "lucide-react";
import type { MarketItem } from "../types";

interface Props {
  markets: MarketItem[];
  selected: string[];
  onSave: (pairs: string[]) => void;
  onClose: () => void;
}

const AUTO_THRESHOLDS = [0, 60, 65, 70, 75, 80, 85, 90];

export function PairsSheet({ markets, selected, onSave, onClose }: Props) {
  const [tab, setTab] = useState<"REAL" | "OTC">("OTC");
  const [filter, setFilter] = useState<"ALL" | "SELECTED">("ALL");
  const [search, setSearch] = useState("");
  const [autoMin, setAutoMin] = useState<number>(0);
  const [draft, setDraft] = useState<Set<string>>(new Set(selected));

  const applyAuto = (threshold: number) => {
    setAutoMin(threshold);
    if (threshold === 0) return;
    const next = new Set<string>();
    for (const m of markets) {
      if ((m.payout ?? 0) >= threshold) next.add(m.symbol);
    }
    setDraft(next);
  };

  const toggle = (symbol: string) => {
    setAutoMin(0);
    setDraft((prev) => {
      const next = new Set(prev);
      if (next.has(symbol)) next.delete(symbol);
      else next.add(symbol);
      return next;
    });
  };

  const realCount = markets.filter((m) => !m.is_otc).length;
  const otcCount = markets.filter((m) => m.is_otc).length;
  const realSelected = markets.filter((m) => !m.is_otc && draft.has(m.symbol)).length;
  const otcSelected = markets.filter((m) => m.is_otc && draft.has(m.symbol)).length;

  const filtered = useMemo(() => {
    return markets
      .filter((m) => (tab === "OTC" ? m.is_otc : !m.is_otc))
      .filter((m) => (filter === "SELECTED" ? draft.has(m.symbol) : true))
      .filter((m) =>
        `${m.symbol} ${m.name}`.toLowerCase().includes(search.trim().toLowerCase())
      )
      .sort((a, b) => (b.payout ?? 0) - (a.payout ?? 0));
  }, [markets, tab, filter, search, draft]);

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-header">
          <strong>Currency Pairs</strong>
          <button className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <div className="sheet-body">
          <div className="card" style={{ padding: 10 }}>
            <div className="muted" style={{ marginBottom: 8 }}>
              Auto-Select by Payout % (Live)
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              {AUTO_THRESHOLDS.map((t) => (
                <button
                  key={t}
                  className={`btn ${autoMin === t ? "btn-primary" : "btn-ghost"}`}
                  style={{ minHeight: 34, padding: "0 10px", fontSize: 12 }}
                  onClick={() => applyAuto(t)}
                >
                  {t === 0 ? "Manual" : `${t}%+`}
                </button>
              ))}
            </div>
          </div>

          <div className="segmented">
            <button className={tab === "REAL" ? "active" : ""} onClick={() => setTab("REAL")}>
              REAL ({realSelected}/{realCount})
            </button>
            <button className={tab === "OTC" ? "active" : ""} onClick={() => setTab("OTC")}>
              OTC ({otcSelected}/{otcCount})
            </button>
          </div>

          <div style={{ position: "relative" }}>
            <Search
              size={16}
              color="#8C9AB0"
              style={{ position: "absolute", left: 12, top: 14 }}
            />
            <input
              className="input"
              style={{ paddingLeft: 36 }}
              placeholder={`Search ${tab} pairs...`}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <div className="row">
            <div style={{ display: "flex", gap: 6 }}>
              <button
                className={`btn ${filter === "ALL" ? "btn-primary" : "btn-ghost"}`}
                style={{ minHeight: 34, padding: "0 10px", fontSize: 12 }}
                onClick={() => setFilter("ALL")}
              >
                All
              </button>
              <button
                className={`btn ${filter === "SELECTED" ? "btn-primary" : "btn-ghost"}`}
                style={{ minHeight: 34, padding: "0 10px", fontSize: 12 }}
                onClick={() => setFilter("SELECTED")}
              >
                Selected ({draft.size})
              </button>
            </div>
            <button
              className="btn btn-ghost"
              style={{ minHeight: 34, padding: "0 10px", fontSize: 12 }}
              onClick={() => {
                setAutoMin(0);
                setDraft(new Set());
              }}
            >
              Clear
            </button>
          </div>

          {filtered.length === 0 ? (
            <div className="muted" style={{ textAlign: "center", padding: 24 }}>
              No pairs match this filter.
            </div>
          ) : (
            <div className="pair-grid">
              {filtered.map((m) => {
                const isSel = draft.has(m.symbol);
                const p = m.payout ?? 0;
                const pColor = p >= 80 ? "var(--up)" : p >= 65 ? "var(--warn)" : "var(--down)";
                return (
                  <button
                    key={m.symbol}
                    className={`pair-chip ${isSel ? "selected" : ""}`}
                    onClick={() => toggle(m.symbol)}
                  >
                    <span style={{ textAlign: "left" }}>
                      <div>{m.name.replace(" OTC", "")}</div>
                      {m.is_otc && (
                        <div className="muted" style={{ fontSize: 10 }}>
                          OTC
                        </div>
                      )}
                    </span>
                    <span style={{ color: pColor }}>{p}%</span>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="sheet-footer row">
          <div className="muted">
            REAL: {realSelected} · OTC: {otcSelected}
          </div>
          <button className="btn btn-primary" onClick={() => onSave(Array.from(draft))}>
            Save Pairs
          </button>
        </div>
      </div>
    </div>
  );
}
