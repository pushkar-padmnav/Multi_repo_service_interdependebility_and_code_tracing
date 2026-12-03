import { useEffect, useMemo, useRef, useState } from "react";
import { api, Relation, RelationState, ReviewItem, View } from "../api";
import { shortId } from "./bits";
import ServiceGraph from "./ServiceGraph";

type Open = (repo: string, page: string) => void;
type Filter = "all" | "review" | "confirmed" | "changed";

const STATE: Record<RelationState, { label: string; cls: string }> = {
  confirmed: { label: "Confirmed", cls: "st-confirmed" },
  confirmed_by_you: { label: "Confirmed by you", cls: "st-confirmed" },
  needs_review: { label: "Needs review", cls: "st-review" },
  changed: { label: "Changed by you", cls: "st-changed" },
  removed: { label: "Removed by you", cls: "st-removed" },
};
const inFilter = (f: Filter, s: RelationState) =>
  f === "all" || (f === "review" && s === "needs_review") || (f === "confirmed" && (s === "confirmed" || s === "confirmed_by_you"))
  || (f === "changed" && (s === "changed" || s === "removed"));

const edgeId = (from: string, to: string, type: string) => `${from}->${to}:${type}`;
function callText(r: Relation) {
  const t = r.target && r.target !== "runtime" ? r.target : r.target === "runtime" ? "(runtime URL) " : "";
  return `${r.method || ""} ${r.path && t.endsWith(r.path) ? t : t + (r.path || "")}`.trim();
}

export default function ReviewList({ traceId, view, onChanged, onOpenRepo }: { traceId: number; view: View; onChanged: () => Promise<unknown> | void; onOpenRepo: Open }) {
  const rels = view.relations || [];
  const [filter, setFilter] = useState<Filter>(() => (rels.some((r) => r.state === "needs_review") ? "review" : "all"));
  const [selKey, setSelKey] = useState<string | null>(null);
  const listRef = useRef<HTMLDivElement>(null);

  const counts = useMemo(() => ({
    all: rels.length, review: rels.filter((r) => inFilter("review", r.state)).length,
    confirmed: rels.filter((r) => inFilter("confirmed", r.state)).length, changed: rels.filter((r) => inFilter("changed", r.state)).length,
  }), [rels]);

  // group by the originally mapped service pair, so a relation stays in its place after it is changed
  const groups = useMemo(() => {
    const m = new Map<string, Relation[]>();
    rels.filter((r) => inFilter(filter, r.state)).forEach((r) => {
      const k = edgeId(r.from, r.original_to, r.type);
      m.set(k, [...(m.get(k) || []), r]);
    });
    return [...m.entries()];
  }, [rels, filter]);

  const sel = rels.find((r) => r.key === selKey) || null;
  const highlight = sel ? { edgeId: sel.to ? edgeId(sel.from, sel.to, sel.type) : undefined, nodes: [sel.from, sel.to || sel.original_to] } : null;

  const selectFromGraph = (eid: string) => {
    const r = rels.find((x) => x.to && edgeId(x.from, x.to, x.type) === eid);
    if (!r) return;
    if (!inFilter(filter, r.state)) setFilter("all");
    setSelKey(r.key);
  };
  useEffect(() => {
    if (!selKey) return;
    const el = listRef.current?.querySelector(`[data-key="${CSS.escape(selKey)}"]`);
    el?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [selKey, filter]);

  return (
    <div className="relations">
      <div className="rel-list" ref={listRef}>
        <p className="muted small">Every call between services is listed. <b>Confirmed</b> ones were proven from the wikis; <b>Needs review</b> ones
          were matched on weaker evidence. Confirm, change or remove any of them. The graph and the Service view follow your choices.</p>
        <div className="row wrap filters">
          {([["all", "All"], ["review", "Needs review"], ["confirmed", "Confirmed"], ["changed", "Changed by you"]] as [Filter, string][]).map(([k, l]) => (
            <button key={k} className={"chip-btn" + (filter === k ? " on" : "")} onClick={() => setFilter(k)}>{l} <span className="muted">{counts[k]}</span></button>
          ))}
        </div>
        {!groups.length && <div className="card empty">Nothing here.</div>}
        {groups.map(([gk, items]) => (
          <div key={gk} className="card rel-group">
            <div className="rel-group-h"><b>{shortId(items[0].from)}</b> → <b>{shortId(items[0].original_to)}</b>
              <span className="muted small"> · {items[0].type} · {items.length} call{items.length > 1 ? "s" : ""}</span></div>
            {items.map((r) => <RelationRow key={r.key} r={r} view={view} traceId={traceId} selected={r.key === selKey}
              onSelect={() => setSelKey(r.key)} onChanged={onChanged} onOpenRepo={onOpenRepo} />)}
          </div>
        ))}
        {(view.questions || []).length > 0 && <>
          <h3>Other questions from the run</h3>
          {view.questions.map((q) => <QuestionCard key={q.key} traceId={traceId} item={q} onChanged={onChanged} />)}
        </>}
      </div>
      <div className="rel-graph">
        <div className="rel-graph-box">
          <ServiceGraph view={view} highlight={highlight} focus onEdgeClick={selectFromGraph} onPaneClick={() => setSelKey(null)} />
        </div>
        <div className="muted small">{sel ? <>Selected: <b>{shortId(sel.from)}</b> → <b>{sel.to ? shortId(sel.to) : "(removed)"}</b> {sel.endpoint && <code>{sel.endpoint}</code>}</>
          : "Click a call to see it on the graph, or click an arrow to find its calls."}</div>
      </div>
    </div>
  );
}

function RelationRow({ r, view, traceId, selected, onSelect, onChanged, onOpenRepo }:
  { r: Relation; view: View; traceId: number; selected: boolean; onSelect: () => void; onChanged: () => Promise<unknown> | void; onOpenRepo: Open }) {
  const [editing, setEditing] = useState(false);
  const [pick, setPick] = useState(-1);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const st = STATE[r.state];
  const decide = async (body: object, note = "") => {
    setBusy(true); setErr("");
    try { await api.post(`/api/traces/${traceId}/decisions`, { key: r.key, note: note || null, ...body }); setEditing(false); await onChanged(); }
    catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const undo = async () => { setBusy(true); try { await api.del(`/api/traces/${traceId}/decisions?key=${encodeURIComponent(r.key)}`); await onChanged(); } finally { setBusy(false); } };
  const evPage = r.evidence?.[0]?.page;
  const repoOf = (sid: string) => view.nodes.find((n) => n.id === sid)?.repo;

  return (
    <div data-key={r.key} className={"rel" + (selected ? " sel" : "")} onClick={onSelect}>
      <div className="row wrap rel-h">
        <span className={"pill " + st.cls}>{st.label}</span>
        <code className="url">{callText(r)}</code>
        <span>→ {r.to ? <><b>{shortId(r.to)}</b> {r.endpoint && <code>{r.endpoint}</code>}</> : <span className="muted">not a dependency</span>}</span>
        {r.status && <span className="muted small">({r.status})</span>}
      </div>
      {(r.state === "changed" || r.state === "removed") && (
        <div className="muted small">Originally mapped to {shortId(r.original_to)} {r.original_endpoint && <code>{r.original_endpoint}</code>}</div>
      )}
      {r.decided?.note && <div className="muted small">Note: {r.decided.note}</div>}
      {r.reason && r.state === "needs_review" && <div className="small reason">{r.question_reason || r.reason}</div>}
      {evPage && <div className="small"><a href="#" onClick={(e) => { e.preventDefault(); const repo = r.evidence?.[0]?.repo || repoOf(r.from); if (repo) onOpenRepo(repo, evPage.replace(/^[^/]+\/openwiki\//, "").replace(/^openwiki\//, "")); }}>evidence: {evPage}</a></div>}

      {r.state === "needs_review" && r.options.length > 1 && !editing && (
        <div className="options" onClick={(e) => e.stopPropagation()}>
          {r.options.map((o, i) => (
            <label key={i} className={"option" + (pick === i ? " picked" : "")}>
              <input type="radio" name={r.key} checked={pick === i} onChange={() => setPick(i)} />
              <div><b>{shortId(o.service)}</b> <code>{o.endpoint}</code><div className="muted small">{o.why}{o.fit != null && ` · payload fit ${o.fit}`}</div></div>
            </label>
          ))}
        </div>
      )}
      {!editing && (
        <div className="row wrap rel-actions" onClick={(e) => e.stopPropagation()}>
          {r.state === "needs_review" && (r.options.length > 1
            ? <button className="primary small" disabled={pick < 0 || busy} onClick={() => decide({ service: r.options[pick].service, endpoint: r.options[pick].endpoint })}>Confirm choice</button>
            : <button className="primary small" disabled={busy} onClick={() => decide({ service: r.to, endpoint: r.endpoint })}>Confirm</button>)}
          <button className="ghost small" disabled={busy} onClick={() => { onSelect(); setEditing(true); }}>Modify</button>
          {r.decided && <button className="ghost small" disabled={busy} onClick={undo}>Undo</button>}
        </div>
      )}
      {editing && <ModifyForm r={r} view={view} busy={busy} onCancel={() => setEditing(false)} onSave={decide} />}
      {err && <div className="error small">{err}</div>}
    </div>
  );
}

function ModifyForm({ r, view, busy, onCancel, onSave }: { r: Relation; view: View; busy: boolean; onCancel: () => void; onSave: (body: object, note?: string) => void }) {
  const [svc, setSvc] = useState(r.to || r.original_to);
  const [ep, setEp] = useState(r.endpoint || r.original_endpoint || "");
  const [note, setNote] = useState(r.decided?.note || "");
  const targets = view.nodes.filter((n) => n.id !== r.from);
  const eps = view.nodes.find((n) => n.id === svc)?.serves.map((s) => `${s.method ? s.method + " " : ""}${s.path}`) || [];
  const listId = `eps-${r.key.replace(/[^a-z0-9]/gi, "")}`;
  return (
    <div className="modify" onClick={(e) => e.stopPropagation()}>
      <label>Calls service
        <select value={svc} onChange={(e) => { setSvc(e.target.value); setEp(""); }}>
          {targets.map((n) => <option key={n.id} value={n.id}>{n.name} ({n.repo || n.kind})</option>)}
        </select>
      </label>
      <label>Endpoint
        <input list={listId} value={ep} placeholder={eps.length ? "Pick or type an endpoint" : "Type the endpoint, e.g. GET /orders"} onChange={(e) => setEp(e.target.value)} />
        <datalist id={listId}>{eps.map((x) => <option key={x} value={x} />)}</datalist>
      </label>
      <input placeholder="Note (optional): why you changed it" value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="row wrap">
        <button className="primary small" disabled={busy || !svc} onClick={() => onSave({ service: svc, endpoint: ep || null }, note)}>Save</button>
        <button className="ghost small danger" disabled={busy} onClick={() => onSave({ none: true }, note)}>Not a real dependency</button>
        <button className="ghost small" disabled={busy} onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}

function QuestionCard({ traceId, item, onChanged }: { traceId: number; item: ReviewItem; onChanged: () => Promise<unknown> | void }) {
  const [pick, setPick] = useState(-1);
  const d = item.decided;
  const decide = async (body: object) => { await api.post(`/api/traces/${traceId}/decisions`, { key: item.key, ...body }); await onChanged(); };
  const undo = async () => { await api.del(`/api/traces/${traceId}/decisions?key=${encodeURIComponent(item.key)}`); await onChanged(); };
  return (
    <div className={"card review-card" + (d ? " decided" : "")}>
      <div className="row"><span className="pill st-review">{item.scenario}</span><div className="spacer" />{d && <span className="ok small">Answered</span>}</div>
      <h3>{item.question}</h3>
      {item.reason && <p className="muted small">{item.reason}</p>}
      {item.options.length > 0 && <div className="options">{item.options.map((o, i) => (
        <label key={i} className={"option" + (pick === i ? " picked" : "")}>
          <input type="radio" name={item.key} checked={pick === i} onChange={() => setPick(i)} disabled={!!d} />
          <div><b>{shortId(o.service)}</b> <code>{o.endpoint}</code><div className="muted small">{o.why}</div></div>
        </label>))}</div>}
      {!d ? <div className="row wrap">
        {item.options.length > 0 && <button className="primary small" disabled={pick < 0} onClick={() => decide({ service: item.options[pick].service, endpoint: item.options[pick].endpoint })}>Confirm</button>}
        <button className="ghost small" onClick={() => decide({ none: true })}>{item.options.length ? "None of these" : "Dismiss"}</button>
      </div> : <button className="ghost small" onClick={undo}>Undo</button>}
    </div>
  );
}
