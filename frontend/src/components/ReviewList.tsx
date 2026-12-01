import { useState } from "react";
import { api, ReviewItem, View } from "../api";
import { shortId } from "./bits";

type Open = (repo: string, page: string) => void;

export default function ReviewList({ traceId, view, onChanged, onOpenRepo }: { traceId: number; view: View; onChanged: () => void; onOpenRepo: Open }) {
  if (!view.review.length) return (
    <div className="card empty">
      <b>Nothing needs confirmation.</b> Every mapped call either agreed with its payload or was settled from the wikis.
      {view.open_questions.length > 0 && <><h3>Open questions from the wikis</h3><ul>{view.open_questions.slice(0, 20).map((q, i) => <li key={i}>{q}</li>)}</ul></>}
    </div>
  );
  return (
    <div className="review">
      <p className="muted">These calls could not be settled automatically. Pick the service each one really reaches. Your choice updates the service view.</p>
      {view.review.map((r) => <ReviewCard key={r.key} traceId={traceId} item={r} onChanged={onChanged} onOpenRepo={onOpenRepo} repos={view.repos} />)}
    </div>
  );
}

function evLink(page: string, repos: string[], fallbackRepo?: string | null) {
  // "orders/openwiki/x.md#h" or "openwiki/x.md#h" (caller's repo)
  const parts = page.split("/");
  if (parts.length > 1 && repos.includes(parts[0])) return { repo: parts[0], page: parts.slice(1).join("/").replace(/^openwiki\//, "") };
  const repo = fallbackRepo && repos.find((r) => fallbackRepo.startsWith(r + "/"));
  return repo ? { repo, page: page.replace(/^openwiki\//, "") } : null;
}

function ReviewCard({ traceId, item, onChanged, onOpenRepo, repos }: { traceId: number; item: ReviewItem; onChanged: () => void; onOpenRepo: Open; repos: string[] }) {
  const decidedIdx = item.decided ? item.options.findIndex((o) => o.service === item.decided?.service) : -1;
  const [pick, setPick] = useState<number>(decidedIdx);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const decide = async (body: object) => {
    setBusy(true);
    try { await api.post(`/api/traces/${traceId}/decisions`, { key: item.key, note, ...body }); onChanged(); } finally { setBusy(false); }
  };
  const undo = async () => { await api.del(`/api/traces/${traceId}/decisions?key=${encodeURIComponent(item.key)}`); onChanged(); };
  const d = item.decided;
  return (
    <div className={"card review-card" + (d ? " decided" : "")}>
      <div className="row"><span className="pill s-review">{item.scenario}</span><div className="spacer" />
        {d && <span className="ok small">Confirmed: {d.none ? (item.options.length ? "none of these" : "not a real dependency") : d.service ? `${shortId(d.service)} ${d.endpoint || ""}` : "kept as mapped"}</span>}</div>
      {item.caller ? (
        <h3>Which service does <code>{shortId(item.caller)}</code> reach with <code>{item.method} {item.target && item.target !== "runtime" ? item.target : ""}{item.path && !(item.target || "").endsWith(item.path) ? item.path : ""}</code>?</h3>
      ) : <h3>{item.question}</h3>}
      {item.reason && <p className="muted small">{item.reason}</p>}
      {item.evidence && item.evidence.length > 0 && (
        <div className="small">Evidence: {item.evidence.map((e, i) => {
          const l = evLink(e.page, repos, item.caller);
          return <span key={i}>{i > 0 && " · "}{l ? <a href="#" onClick={(x) => { x.preventDefault(); onOpenRepo(l.repo, l.page); }}>{e.page}</a> : <code>{e.page}</code>}</span>;
        })}</div>
      )}
      {item.options.length > 0 && <div className="options">
        {item.options.map((o, i) => (
          <label key={i} className={"option" + (pick === i ? " picked" : "")}>
            <input type="radio" name={item.key} checked={pick === i} onChange={() => setPick(i)} disabled={!!d} />
            <div><b>{shortId(o.service)}</b> <code>{o.endpoint}</code><div className="muted small">{o.why}{o.fit != null && ` · payload fit ${o.fit}`}</div></div>
          </label>
        ))}
      </div>}
      {!d ? (
        <div className="row wrap">
          <input placeholder="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
          {item.options.length > 0 ? <>
            <button className="primary" disabled={pick < 0 || busy} onClick={() => decide({ service: item.options[pick].service, endpoint: item.options[pick].endpoint })}>Confirm</button>
            <button className="ghost" disabled={busy} onClick={() => decide({ none: true })}>None of these</button>
          </> : <>
            <button className="primary" disabled={busy} onClick={() => decide({})}>Keep as mapped</button>
            <button className="ghost" disabled={busy} onClick={() => decide({ none: true })}>Not a real dependency</button>
          </>}
        </div>
      ) : <>{d.note && <div className="muted small">Note: {d.note}</div>}<button className="ghost small" onClick={undo}>Undo</button></>}
    </div>
  );
}
