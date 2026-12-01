import { useEffect, useMemo } from "react";
import { Background, Controls, Edge as RFEdge, MarkerType, Node as RFNode, ReactFlow, Handle, Position, NodeProps, useReactFlow, ReactFlowProvider } from "@xyflow/react";
import dagre from "@dagrejs/dagre";
import { ServiceNode, View } from "../api";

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
  const d = data as { n: ServiceNode; selected: boolean; dim: boolean; review: boolean };
  return (
    <div className={"svc" + (d.selected ? " sel" : "") + (d.dim ? " dim" : "") + (d.n.kind === "external" ? " ext" : "")}>
      <Handle type="target" position={Position.Top} />
      <div className="svc-name">{d.n.name}{d.review && <span className="dot-review" title="Needs confirmation" />}</div>
      <div className="svc-sub">{d.n.repo}{d.n.kind ? ` · ${d.n.kind}` : ""}</div>
      <div className="svc-host">{d.n.hostnames.length ? d.n.hostnames.map((h) => <code key={h}>{h}</code>) : <span className="muted">no hostname stated</span>}</div>
      <Handle type="source" position={Position.Bottom} />
    </div>
  );
}
const nodeTypes = { svc: ServiceCard };

export type Highlight = { edgeId?: string; nodes?: string[] } | null;

type Props = {
  view: View; highlight?: Highlight; selectedNode?: string | null; focus?: boolean;
  onNodeClick?: (id: string) => void; onEdgeClick?: (id: string) => void; onPaneClick?: () => void;
};

/** The service graph used by the Service view and the review page. With `focus`, the view pans to the highlight. */
export default function ServiceGraph(props: Props) {
  return <ReactFlowProvider><Inner {...props} /></ReactFlowProvider>;
}

function Inner({ view, highlight, selectedNode, focus, onNodeClick, onEdgeClick, onPaneClick }: Props) {
  const pos = useMemo(() => layout(view), [view]);
  const reviewSvcs = useMemo(() => new Set((view.relations || []).filter((r) => r.state === "needs_review").map((r) => r.from)), [view]);
  const hiNodes = new Set(highlight?.nodes || []);
  const anyHi = !!highlight && (hiNodes.size > 0 || !!highlight.edgeId);

  const nodes: RFNode[] = view.nodes.map((n) => ({ id: n.id, type: "svc", position: pos(n.id),
    data: { n, selected: selectedNode === n.id || hiNodes.has(n.id), dim: anyHi && !hiNodes.has(n.id), review: reviewSvcs.has(n.id) } }));
  const edges: RFEdge[] = view.edges.map((e) => {
    const queue = e.type === "queue";
    const hi = highlight?.edgeId === e.id;
    const dash = e.status === "likely" || e.status === "inferred" ? "6 4" : e.status === "candidate" ? "2 4" : undefined;
    const color = hi ? "var(--accent)" : e.needs_review ? "var(--bad)" : queue ? "var(--queue)" : e.status === "confirmed" ? "var(--good)" : "var(--edge)";
    const label = queue ? `queue: ${e.calls[0]?.endpoint?.replace(/^queue /, "").split(" ")[0] || ""}` : `${e.calls.length} call${e.calls.length > 1 ? "s" : ""}`;
    return { id: e.id, source: e.from, target: e.to, label, animated: queue || hi,
      style: { stroke: color, strokeWidth: hi ? 4 : 2, strokeDasharray: dash, opacity: anyHi && !hi ? 0.35 : 1 },
      labelStyle: { fontSize: 11 }, labelBgPadding: [4, 2] as [number, number], labelBgBorderRadius: 4, zIndex: hi ? 10 : 0,
      markerEnd: { type: MarkerType.ArrowClosed, color } };
  });

  const rf = useReactFlow();
  const key = (highlight?.nodes || []).join(",");
  useEffect(() => {
    if (!focus || !highlight?.nodes?.length) return;
    const ids = highlight.nodes.filter((id) => view.nodes.some((n) => n.id === id)).map((id) => ({ id }));
    if (ids.length) setTimeout(() => rf.fitView({ nodes: ids, duration: 400, padding: 0.6, maxZoom: 1.1 }), 30);
  }, [key, focus]);

  return (
    <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} fitView minZoom={0.2}
      onNodeClick={(_, n) => onNodeClick?.(n.id)} onEdgeClick={(_, e) => onEdgeClick?.(e.id)}
      onPaneClick={() => onPaneClick?.()} proOptions={{ hideAttribution: true }}>
      <Background gap={20} /><Controls showInteractive={false} />
    </ReactFlow>
  );
}
