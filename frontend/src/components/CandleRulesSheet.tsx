import { useState } from "react";
import { Delete, X } from "lucide-react";
import {
  CANDLE_PATTERNS,
  type CandlePreset,
  type CombineMode,
  type SelectedSequence,
} from "../types";

interface Props {
  presets: CandlePreset[];
  sequences: SelectedSequence[];
  patterns: string[];
  combineMode: CombineMode;
  onSave: (data: {
    sequences: SelectedSequence[];
    patterns: string[];
    combineMode: CombineMode;
  }) => void;
  onClose: () => void;
}

export function CandleRulesSheet({
  presets,
  sequences,
  patterns,
  combineMode,
  onSave,
  onClose,
}: Props) {
  const [tab, setTab] = useState<"COMBOS" | "PATTERNS">("COMBOS");
  const [draftSeq, setDraftSeq] = useState<SelectedSequence[]>(sequences);
  const [draftPat, setDraftPat] = useState<Set<string>>(new Set(patterns));
  const [mode, setMode] = useState<CombineMode>(combineMode);

  // Custom sequence builder
  const [builder, setBuilder] = useState<string[]>(["G", "G", "R"]);
  const [dir, setDir] = useState<"CALL" | "PUT">("CALL");
  const [bodyFilter, setBodyFilter] = useState("any");
  const [mirror, setMirror] = useState(true);

  const addCandle = (c: "G" | "R" | "D") => {
    if (builder.length < 10) setBuilder([...builder, c]);
  };

  const addCustom = () => {
    if (builder.length === 0) return;
    setDraftSeq([
      ...draftSeq,
      {
        id: `custom_${Date.now()}`,
        sequence: builder.join(" "),
        direction: dir,
        timeframe: "M1",
        body_filter: bodyFilter,
        mirror,
        label: "untested",
      },
    ]);
  };

  const addPreset = (p: CandlePreset) => {
    if (draftSeq.some((s) => s.id === p.id)) return;
    setDraftSeq([...draftSeq, { ...p }]);
  };

  const togglePattern = (id: string) => {
    setDraftPat((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-header">
          <strong>Candle Rules</strong>
          <button className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <div className="sheet-body">
          <div className="segmented">
            <button className={tab === "COMBOS" ? "active" : ""} onClick={() => setTab("COMBOS")}>
              Combos ({draftSeq.length})
            </button>
            <button
              className={tab === "PATTERNS" ? "active" : ""}
              onClick={() => setTab("PATTERNS")}
            >
              Patterns ({draftPat.size})
            </button>
          </div>

          {tab === "COMBOS" ? (
            <>
              <div className="card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <div className="row">
                  <span className="label">Custom Sequence</span>
                  <span className="muted">{builder.length}/10</span>
                </div>
                <div className="row" style={{ justifyContent: "center", minHeight: 32 }}>
                  <div className="candle-strip">
                    {builder.map((c, idx) => (
                      <span key={idx} className={`mini-candle ${c}`} />
                    ))}
                  </div>
                  <span className={`badge ${dir === "CALL" ? "badge-up" : "badge-down"}`}>
                    {dir === "CALL" ? "▲ BUY" : "▼ SELL"}
                  </span>
                </div>
                <div style={{ display: "flex", gap: 6 }}>
                  <button className="btn btn-ghost" style={{ flex: 1 }} onClick={() => addCandle("G")}>
                    + Green
                  </button>
                  <button className="btn btn-ghost" style={{ flex: 1 }} onClick={() => addCandle("R")}>
                    + Red
                  </button>
                  <button className="btn btn-ghost" style={{ flex: 1 }} onClick={() => addCandle("D")}>
                    + Doji
                  </button>
                  <button
                    className="btn btn-ghost"
                    onClick={() => setBuilder(builder.slice(0, -1))}
                    aria-label="Backspace"
                  >
                    <Delete size={16} />
                  </button>
                </div>
                <div className="grid-2">
                  <button
                    className={`btn ${dir === "CALL" ? "btn-up" : "btn-ghost"}`}
                    onClick={() => setDir("CALL")}
                  >
                    ▲ BUY (CALL)
                  </button>
                  <button
                    className={`btn ${dir === "PUT" ? "btn-danger" : "btn-ghost"}`}
                    onClick={() => setDir("PUT")}
                  >
                    ▼ SELL (PUT)
                  </button>
                </div>
                <select
                  className="select"
                  value={bodyFilter}
                  onChange={(e) => setBodyFilter(e.target.value)}
                >
                  <option value="any">Body filter: Any body</option>
                  <option value="all_0.6_atr">Body filter: All ≥ 0.6× ATR</option>
                  <option value="last_1.5_atr">Body filter: Last ≥ 1.5× ATR</option>
                </select>
                <div className="row">
                  <span className="muted">Auto-Mirror (watch opposite too)</span>
                  <button
                    className={`btn ${mirror ? "btn-up" : "btn-ghost"}`}
                    style={{ minHeight: 34, padding: "0 12px", fontSize: 12 }}
                    onClick={() => setMirror(!mirror)}
                  >
                    {mirror ? "ON" : "OFF"}
                  </button>
                </div>
                <button className="btn btn-primary btn-full" onClick={addCustom}>
                  + Add Combination
                </button>
              </div>

              <div className="row">
                <span className="label">Presets (07:00–20:00 UTC)</span>
                <span className="badge badge-warn">untested</span>
              </div>
              {presets.map((p) => {
                const added = draftSeq.some((s) => s.id === p.id);
                return (
                  <div key={p.id} className="card" style={{ padding: 12 }}>
                    <div className="row">
                      <div className="candle-strip">
                        {p.sequence.split(" ").map((c, idx) => (
                          <span key={idx} className={`mini-candle ${c}`} />
                        ))}
                      </div>
                      <span className={`badge ${p.direction === "CALL" ? "badge-up" : "badge-down"}`}>
                        {p.direction === "CALL" ? "▲ BUY" : "▼ SELL"}
                      </span>
                      <span className="badge badge-muted">{p.timeframe}</span>
                      <button
                        className={`btn ${added ? "btn-ghost" : "btn-primary"}`}
                        style={{ minHeight: 34, padding: "0 10px", fontSize: 12 }}
                        onClick={() =>
                          added
                            ? setDraftSeq(draftSeq.filter((s) => s.id !== p.id))
                            : addPreset(p)
                        }
                      >
                        {added ? "Added" : "+ Add"}
                      </button>
                    </div>
                    <div className="muted" style={{ marginTop: 6 }}>
                      {p.body_filter} · {p.label}
                    </div>
                  </div>
                );
              })}
            </>
          ) : (
            CANDLE_PATTERNS.map((pat) => {
              const on = draftPat.has(pat.id);
              return (
                <div key={pat.id} className="card" style={{ padding: 12 }}>
                  <div className="row">
                    <strong>{pat.name}</strong>
                    <button
                      className={`btn ${on ? "btn-up" : "btn-ghost"}`}
                      style={{ minHeight: 34, padding: "0 12px", fontSize: 12 }}
                      onClick={() => togglePattern(pat.id)}
                    >
                      {on ? "Enabled" : "+ Enable"}
                    </button>
                  </div>
                  <div className="muted" style={{ marginTop: 6 }}>
                    {pat.summary}
                  </div>
                  <div style={{ fontSize: 12, marginTop: 6 }}>{pat.entry}</div>
                </div>
              );
            })
          )}

          <div className="row" style={{ marginTop: 4 }}>
            <span className="muted">Combine with Indicators</span>
            <div className="segmented" style={{ width: 190 }}>
              <button className={mode === "AND" ? "active" : ""} onClick={() => setMode("AND")}>
                AND
              </button>
              <button className={mode === "OR" ? "active" : ""} onClick={() => setMode("OR")}>
                OR
              </button>
            </div>
          </div>
        </div>

        <div className="sheet-footer">
          <button
            className="btn btn-up btn-full"
            onClick={() =>
              onSave({
                sequences: draftSeq,
                patterns: Array.from(draftPat),
                combineMode: mode,
              })
            }
          >
            Save Candle Rules
          </button>
        </div>
      </div>
    </div>
  );
}
