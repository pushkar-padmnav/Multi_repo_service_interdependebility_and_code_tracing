import { useMemo, useState } from "react";
import { Background, Controls, Edge as RFEdge, MarkerType, Node as RFNode, ReactFlow, Handle, Position, NodeProps } from "@xyflow/react";
import dagre from "@dagrejs/dagre";
import { Edge, EdgeCall, Evidence, ServiceNode, View } from "../api";
import { PayloadBox, StatusPill, shortId } from "./bits";
import WikiBrowser from "./WikiBrowser";

type Sel = { kind: "node"; id: string } | { kind: "edge"; id: string } | null;
type WikiTarget = { repo: string; page: string } | null;

const W = 210, H = 74;

function layout(view: View) {
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: "TB", nodesep: 50, ranksep: 90 });
  g.setDefaultEdgeLabel(() => ({}));
  view.nodes.forEach((n) => g.setNode(n.id, { width: W, height: H }));
  view.edges.forEach((e) => g.setEdge(e.from, e.to));
  dagre.layout(g);
  return (id: string) => { const p = g.node(id); return p ? { x: p.x - W / 2, y: p.y - H / 2 } : { x: 0, y: 0 }; };
}

function ServiceCard({ data }: NodeProps) {
  const d = data as { n: ServiceNode; selected: boolean; review: boolean };
  return (
    <div className={"svc" + (d.selected ? " sel" : "") + (d.n.kind === "external" ? " ext" : "")}>
      <Handle type="target" position={Position.Top} />
      <div className="svc-name">{d.n.name}{d.review && <span className="dot-review" title="Needs confirmation" />}</div>
      <div className="svc-sub">{d.n.repo}{d.n.kind ? ` · ${d.n.kind}` : ""}</div>
      <div className="svc-host">{d.n.hostnames.length ? d.n.hostnames.map((h) => <code key={h}>{h}</code>) : <span className="muted">no hostname stated</span>}</div>
      <Handle type="source" position={Position.Bottom} />
    </div>
  );
}
const nodeTypes = { svc: ServiceCard };

function evPage(ev: Evidence[] | undefined) { return ev && ev.length ? ev[0].page : undefined; }

export default function ServiceView({ traceId, view, onOpenRepo, onReview }:
  { traceId: number; view: View; onOpenRepo: (repo: string, page: string) => void; onReview: () => void }) {
  const [sel, setSel] = useState<Sel>(null);
  const [wiki, setWiki] = useState<WikiTarget>(null);
  const byId = useMemo(() => Object.fromEntries(view.nodes.map((n) => [n.id, n])), [view]);
  const reviewSvcs = useMemo(() => new Set(view.review.filter((r) => !r.decided).map((r) => r.caller)), [view]);

  const { nodes, edges } = useMemo(() => {
    const pos = layout(view);
    const nodes: RFNode[] = view.nodes.map((n) => ({ id: n.id, type: "svc", position: pos(n.id),
      data: { n, selected: sel?.kind === "node" && sel.id === n.id, review: reviewSvcs.has(n.id) } }));
    const edges: RFEdge[] = view.edges.map((e) => {
      const queue = e.type === "queue";
      const dash = e.status === "likely" || e.status === "inferred" ? "6 4" : e.status === "candidate" ? "2 4" : undefined;
      const color = e.needs_review ? "var(--bad)" : queue ? "var(--queue)" : e.status === "confirmed" ? "var(--good)" : "var(--edge)";
      const label = queue ? `queue: ${e.calls[0]?.endpoint?.replace(/^queue /, "").split(" ")[0] || ""}` : `${e.calls.length} call${e.calls.length > 1 ? "s" : ""}`;
      return { id: e.id, source: e.from, target: e.to, label, animated: queue,
        style: { stroke: color, strokeWidth: sel?.kind === "edge" && sel.id === e.id ? 3.5 : 2, strokeDasharray: dash },
        labelStyle: { fontSize: 11 }, labelBgPadding: [4, 2] as [number, number], labelBgBorderRadius: 4,
        markerEnd: { type: MarkerType.ArrowClosed, color } };
    });
    return { nodes, edges };
  }, [view, sel, reviewSvcs]);

  const openWiki = (repo: string | undefined, page: string | undefined) => { if (repo) setWiki({ repo, page: (page || "index.md").replace(/^openwiki\//, "") }); };
  const selectedEdge = sel?.kind === "edge" ? view.edges.find((e) => e.id === sel.id) : undefined;
  const selectedNode = sel?.kind === "node" ? byId[sel.id] : undefined;

  return (
    <div className="service-view">
      <div className="sv-head row wrap">
        <span><b>{view.summary.services}</b> services</span><span><b>{view.summary.edges}</b> links</span>
        {view.summary.review_open > 0 && <button className="pill s-review clickable" onClick={onReview}>{view.summary.review_open} need confirmation</button>}
        <div className="spacer" />
        <span className="legend"><i className="l-solid" /> proven <i className="l-dash" /> likely / inferred <i className="l-dot" /> candidate <i className="l-queue" /> queue <i className="l-good" /> confirmed by you</span>
      </div>
      <div className="sv-body">
        <div className="graph">
          <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} fitView minZoom={0.2}
            onNodeClick={(_, n) => setSel({ kind: "node", id: n.id })} onEdgeClick={(_, e) => setSel({ kind: "edge", id: e.id })}
            onPaneClick={() => setSel(null)} proOptions={{ hideAttribution: true }}>
            <Background gap={20} /><Controls showInteractive={false} />
          </ReactFlow>
        </div>
        <aside className="panel">
          {!sel && <Intro view={view} />}
          {selectedNode && <NodePanel n={selectedNode} view={view} openWiki={openWiki} select={setSel} />}
          {selectedEdge && <EdgePanel e={selectedEdge} byId={byId} openWiki={openWiki} />}
        </aside>
      </div>
      {wiki && (
        <div className="drawer">
          <div className="drawer-head row"><b>Wiki</b><span className="muted small">{wiki.repo}</span><div className="spacer" />
            <button className="ghost small" onClick={() => onOpenRepo(wiki.repo, wiki.page)}>Open in repo view</button>
            <button className="ghost small" onClick={() => setWiki(null)}>Close ✕</button></div>
          <WikiBrowser traceId={traceId} repo={wiki.repo} page={wiki.page} compact onNavigate={(p) => setWiki({ ...wiki, page: p })} />
        </div>
      )}
    </div>
  );
}

function Intro({ view }: { view: View }) {
  return (
    <div>
      <h3>How to read this</h3>
      <p className="muted small">Arrows point from the caller to the service it calls, top to bottom from the entry points. Click a service to see its URLs and endpoints, or an arrow to see each call with its sample payloads. Click any URL to open the wiki page behind it.</p>
      {view.flows?.length > 0 && <><h3>Flows</h3>{view.flows.slice(0, 4).map((f) => (
        <details key={f.name}><summary>{f.name}</summary><ol className="small">{f.steps.map((s, i) => <li key={i}>{s}</li>)}</ol></details>))}</>}
    </div>
  );
}

function NodePanel({ n, view, openWiki, select }: { n: ServiceNode; view: View; openWiki: (r: string, p?: string) => void; select: (s: Sel) => void }) {
  const out = view.edges.filter((e) => e.from === n.id), inc = view.edges.filter((e) => e.to === n.id);
  return (
    <div>
      <h2>{n.name}</h2>
      <div className="muted small">repo <a href="#" onClick={(e) => { e.preventDefault(); openWiki(n.repo, "index.md"); }}>{n.repo}</a>{n.language && ` · ${n.language}`}{n.framework && ` / ${n.framework}`}</div>
      <h3>Service URLs</h3>
      {n.hostnames.length ? n.hostnames.map((h) => {
        const listen = n.ports.find((p) => p.role !== "published");
        return <div key={h}><a href="#" className="url" onClick={(e) => { e.preventDefault(); openWiki(n.repo, evPage(n.evidence)); }}>http://{h}{listen && listen.port !== 80 ? `:${listen.port}` : ""}</a></div>;
      }) : <div className="muted small">The wiki states no hostname.</div>}
      <div className="muted small">ports: {n.ports.map((p) => `${p.port}${p.role ? ` (${p.role})` : ""}`).join(", ") || "not stated"}</div>
      <h3>Endpoints ({n.serves.length})</h3>
      {n.serves.map((s, i) => (
        <details key={i} className="ep">
          <summary><code className="m">{s.method}</code> <a href="#" className="url" onClick={(e) => { e.preventDefault(); openWiki(n.repo, evPage(s.evidence)); }}>{s.path}</a>
            {s.summary && <span className="muted small"> {s.summary}</span>}</summary>
          <PayloadBox title="Accepts" p={s.payload.accepts} /><PayloadBox title="Returns" p={s.payload.returns} />
        </details>
      ))}
      {n.messaging.length > 0 && <><h3>Queues</h3>{n.messaging.map((m, i) => <div key={i} className="small">{m.direction} <code>{m.destination}</code> ({m.broker})</div>)}</>}
      <h3>Calls out</h3>{out.length ? out.map((e) => <div key={e.id}><a href="#" onClick={(x) => { x.preventDefault(); select({ kind: "edge", id: e.id }); }}>→ {shortId(e.to)}</a> <StatusPill status={e.status} /></div>) : <div className="muted small">none</div>}
      <h3>Called by</h3>{inc.length ? inc.map((e) => <div key={e.id}><a href="#" onClick={(x) => { x.preventDefault(); select({ kind: "edge", id: e.id }); }}>← {shortId(e.from)}</a> <StatusPill status={e.status} /></div>) : <div className="muted small">none (entry point)</div>}
      {n.notes.length > 0 && <details><summary className="small">Notes ({n.notes.length})</summary><ul className="small">{n.notes.map((x, i) => <li key={i}>{x}</li>)}</ul></details>}
    </div>
  );
}

function EdgePanel({ e, byId, openWiki }: { e: Edge; byId: Record<string, ServiceNode>; openWiki: (r: string, p?: string) => void }) {
  const from = byId[e.from], to = byId[e.to];
  return (
    <div>
      <h2>{shortId(e.from)} → {shortId(e.to)}</h2>
      <div className="row"><StatusPill status={e.status} /><span className="muted small">{e.type} · {e.calls.length} call{e.calls.length > 1 ? "s" : ""}</span></div>
      {e.calls.map((c, i) => <CallCard key={i} c={c} queue={e.type === "queue"} fromRepo={from?.repo} toRepo={to?.repo} openWiki={openWiki} />)}
    </div>
  );
}

function CallCard({ c, queue, fromRepo, toRepo, openWiki }: { c: EdgeCall; queue: boolean; fromRepo?: string; toRepo?: string; openWiki: (r: string, p?: string) => void }) {
  const url = c.caller_target && c.caller_target !== "runtime" ? c.caller_target : `(URL supplied at runtime) ${c.caller_path || ""}`;
  return (
    <div className="call">
      <div className="call-head">
        {!queue && <code className="m">{c.method}</code>}
        <a href="#" className="url" title="Open the caller's wiki page" onClick={(x) => { x.preventDefault(); fromRepo && openWiki(fromRepo, evPage(c.caller_evidence) || evPage(c.evidence)); }}>{url}</a>
      </div>
      <div className="small">→ <a href="#" className="url" title="Open the callee's wiki page" onClick={(x) => { x.preventDefault(); toRepo && openWiki(toRepo, evPage(c.callee_evidence)); }}>{c.endpoint}</a></div>
      <div className="row wrap tags">
        {c.status && <StatusPill status={c.status} />}
        {c.verification && <span className="pill tiny">{c.verification}</span>}
        {c.payload_check && <span className={"pill tiny pc-" + c.payload_check.replace(/\s/g, "-")}>payload {c.payload_check}</span>}
        {c.checks.map((k) => <span key={k} className="chip">{k}</span>)}
      </div>
      {c.decided && <div className="ok small">Confirmed by you{c.decided.endpoint ? `: ${c.decided.endpoint}` : ""}</div>}
      {c.reason && <div className="small reason">{c.reason}</div>}
      {c.warning && <div className="warn small">⚠ {c.warning}</div>}
      {queue ? (
        <div className="pl2"><PayloadBox title="Message published" p={c.payload.message_sent} /><PayloadBox title="Message consumed" p={c.payload.message_received} /></div>
      ) : (
        <>
          <div className="pl2"><PayloadBox title="Caller sends" p={c.payload.sends} /><PayloadBox title="Callee accepts" p={c.payload.accepts} /></div>
          <div className="pl2"><PayloadBox title="Caller reads" p={c.payload.expects} /><PayloadBox title="Callee returns" p={c.payload.returns} /></div>
        </>
      )}
    </div>
  );
}
