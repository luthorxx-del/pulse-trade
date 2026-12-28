import { useMemo, useState } from "react";
import { Plus, Search, Star, X } from "lucide-react";
import { INDICATOR_CATALOG, type SelectedIndicator } from "../types";

interface Props {
  selected: SelectedIndicator[];
  onSave: (items: SelectedIndicator[]) => void;
  onClose: () => void;
}

export function IndicatorsSheet({ selected, onSave, onClose }: Props) {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<"ALL" | "ACTIVE" | "FAV">("ALL");
  const [favs, setFavs] = useState<Set<string>>(new Set(["rsi", "macd", "ema"]));
  const [draft, setDraft] = useState<SelectedIndicator[]>(selected);
  const [editing, setEditing] = useState<SelectedIndicator | null>(null);
  const [editTab, setEditTab] = useState<"PERIODS" | "SIGNAL">("SIGNAL");

  const activeIds = new Set(draft.map((d) => d.id));

  const list = useMemo(() => {
    return INDICATOR_CATALOG.filter((i) => {
      if (filter === "ACTIVE" && !activeIds.has(i.id)) return false;
      if (filter === "FAV" && !favs.has(i.id)) return false;
      return i.name.toLowerCase().includes(search.trim().toLowerCase());
    });
  }, [search, filter, draft, favs]);

  const toggleFav = (id: string) => {
    setFavs((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const openEditor = (id: string, name: string) => {
    const existing = draft.find((d) => d.id === id);
    setEditing(
      existing ?? {
        id,
        name,
        rule: 1,
        withTrend: false,
        params: { period: 14 },
      }
    );
    setEditTab("SIGNAL");
  };

  const saveEditor = () => {
    if (!editing) return;
    setDraft((prev) => {
      const without = prev.filter((p) => p.id !== editing.id);
      return [...without, editing];
    });
    setEditing(null);
  };

  const removeIndicator = (id: string) => {
    setDraft((prev) => prev.filter((p) => p.id !== id));
    setEditing(null);
  };

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-header">
          <strong>{editing ? editing.name : "Indicators (First 15)"}</strong>
          <button
            className="icon-btn"
            onClick={() => (editing ? setEditing(null) : onClose())}
            aria-label="Close"
          >
            <X size={18} />
          </button>
        </div>

        {editing ? (
          <>
            <div className="sheet-body">
              <div className="card" style={{ padding: 12 }}>
                <div className="row" style={{ marginBottom: 8 }}>
                  <span className="muted">Signal Preview</span>
                  <span className="badge badge-up">▲ CALL</span>
                  <span className="badge badge-down">▼ PUT</span>
                </div>
                <div className="muted">
                  Rule #{editing.rule} evaluates both CALL and exact-mirror PUT conditions on closed
                  candles only.
                </div>
              </div>

              <div className="grid-2">
                <button
                  className={`btn ${!editing.withTrend ? "btn-primary" : "btn-ghost"}`}
                  onClick={() => setEditing({ ...editing, withTrend: false })}
                >
                  Any Signal
                </button>
                <button
                  className={`btn ${editing.withTrend ? "btn-primary" : "btn-ghost"}`}
                  onClick={() => setEditing({ ...editing, withTrend: true })}
                >
                  With Trend (EMA 50)
                </button>
              </div>

              <div className="segmented">
                <button
                  className={editTab === "PERIODS" ? "active" : ""}
                  onClick={() => setEditTab("PERIODS")}
                >
                  Periods
                </button>
                <button
                  className={editTab === "SIGNAL" ? "active" : ""}
                  onClick={() => setEditTab("SIGNAL")}
                >
                  Signal Rule
                </button>
              </div>

              {editTab === "PERIODS" ? (
                <div className="card">
                  <label className="label">Primary Period</label>
                  <input
                    type="number"
                    className="input"
                    style={{ marginTop: 6 }}
                    min={2}
                    max={200}
                    value={editing.params.period ?? 14}
                    onChange={(e) =>
                      setEditing({
                        ...editing,
                        params: { ...editing.params, period: Number(e.target.value) || 14 },
                      })
                    }
                  />
                </div>
              ) : (
                <div className="card">
                  <label className="label">Rule Number</label>
                  <select
                    className="select"
                    style={{ marginTop: 6 }}
                    value={editing.rule}
                    onChange={(e) => setEditing({ ...editing, rule: Number(e.target.value) })}
                  >
                    {Array.from({
                      length:
                        INDICATOR_CATALOG.find((i) => i.id === editing.id)?.rules ?? 4,
                    }).map((_, idx) => (
                      <option key={idx + 1} value={idx + 1}>
                        Rule #{idx + 1} (from indicator-rules.md)
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
            <div className="sheet-footer row">
              <button
                className="btn btn-danger"
                onClick={() => removeIndicator(editing.id)}
              >
                Remove
              </button>
              <button className="btn btn-up" onClick={saveEditor}>
                Save Rule
              </button>
            </div>
          </>
        ) : (
          <>
            <div className="sheet-body">
              <div style={{ position: "relative" }}>
                <Search
                  size={16}
                  color="#8C9AB0"
                  style={{ position: "absolute", left: 12, top: 14 }}
                />
                <input
                  className="input"
                  style={{ paddingLeft: 36 }}
                  placeholder="Search indicators..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>

              <div className="segmented">
                <button
                  className={filter === "ALL" ? "active" : ""}
                  onClick={() => setFilter("ALL")}
                >
                  All ({INDICATOR_CATALOG.length})
                </button>
                <button
                  className={filter === "ACTIVE" ? "active" : ""}
                  onClick={() => setFilter("ACTIVE")}
                >
                  Active ({draft.length})
                </button>
                <button
                  className={filter === "FAV" ? "active" : ""}
                  onClick={() => setFilter("FAV")}
                >
                  Favorites
                </button>
              </div>

              {list.map((ind) => {
                const isActive = activeIds.has(ind.id);
                return (
                  <div key={ind.id} className="setup-row" onClick={() => openEditor(ind.id, ind.name)}>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <button
                        className="icon-btn"
                        style={{ minWidth: 32, minHeight: 32 }}
                        onClick={(e) => {
                          e.stopPropagation();
                          toggleFav(ind.id);
                        }}
                        aria-label="Favorite"
                      >
                        <Star
                          size={14}
                          color={favs.has(ind.id) ? "#E7B04B" : "#8C9AB0"}
                          fill={favs.has(ind.id) ? "#E7B04B" : "none"}
                        />
                      </button>
                      <div>
                        <div style={{ fontWeight: 600, fontSize: 14 }}>{ind.name}</div>
                        <div className="muted">
                          {ind.category} · {ind.rules} rules
                        </div>
                      </div>
                    </div>
                    <span className={`badge ${isActive ? "badge-up" : "badge-muted"}`}>
                      {isActive ? "Active" : <Plus size={14} />}
                    </span>
                  </div>
                );
              })}
            </div>
            <div className="sheet-footer">
              <button className="btn btn-up btn-full" onClick={() => onSave(draft)}>
                Save Indicators ({draft.length})
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
