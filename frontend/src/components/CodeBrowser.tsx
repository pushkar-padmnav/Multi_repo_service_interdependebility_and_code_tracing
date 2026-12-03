import { ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";

// Graphify traces have no wiki. A "page" here is one of:
//   "index.md" or ""   -> the repo's knowledge graph (routes, calls, queues, hostnames the walk added)
//   "_graph"           -> Graphify's own code graph picture (graph.html)
//   "<file>#L<n>"      -> the source file, with line n highlighted (the evidence format of Graphify traces)

type Ev = { file: string; lines?: string };
type KgNode = {
  id: string; type: "service" | "route" | "call" | "queue" | "infra"; name?: string; method?: string; path?: string;
  calls_host?: string; url_source?: string; request_field?: string; hostnames?: string[]; ports?: { port: number; role?: string }[];
  direction?: string; destination?: string; exchange?: string; kind?: string; technology?: string; handler?: string;
  language?: string; framework?: string; evidence?: Ev[];
};
type Kg = {
  overlay: { nodes: KgNode[]; edges: unknown[]; seed_verdicts?: Record<string, { verdict: string }> } | null;
  seeds: { seeds: unknown[]; deployment: unknown[] } | null;
  graph: { nodes: number; edges: number; html: boolean } | null;
};
type Folder = { name: string; path: string; dirs: Folder[]; files: string[] };

const enc = encodeURIComponent;
const firstLine = (lines?: string) => (lines || "").match(/\d+/)?.[0];
export const evToPage = (e?: Ev) => (e ? e.file + (firstLine(e.lines) ? `#L${firstLine(e.lines)}` : "") : "index.md");

function buildTree(files: string[]): Folder {
  const root: Folder = { name: "", path: "", dirs: [], files: [] };
  for (const f of files) {
    const parts = f.split("/");
    let cur = root;
    for (const p of parts.slice(0, -1)) {
      let d = cur.dirs.find((x) => x.name === p);
      if (!d) { d = { name: p, path: cur.path ? `${cur.path}/${p}` : p, dirs: [], files: [] }; cur.dirs.push(d); }
      cur = d;
    }
    cur.files.push(f);
  }
  return root;
}

function FileTree({ f, current, onPick }: { f: Folder; current: string; onPick: (p: string) => void }) {
  return (
    <ul className="tree">
      {f.dirs.map((d) => (
        <li key={d.path}><details open={current.startsWith(d.path + "/")}><summary className="code-dir">{d.name}</summary>
          <FileTree f={d} current={current} onPick={onPick} /></details></li>
      ))}
      {f.files.map((p) => (
        <li key={p}><button className={"tree-page" + (current === p ? " active" : "")} onClick={() => onPick(p)}>{p.split("/").pop()}</button></li>
      ))}
    </ul>
  );
}

export default function CodeBrowser({ traceId, repo, page, onNavigate, compact }:
  { traceId: number; repo: string; page: string; onNavigate: (page: string) => void; compact?: boolean }) {
  const base = `/api/traces/${traceId}/repos/${enc(repo)}`;
  const [files, setFiles] = useState<string[]>([]);
  const [kg, setKg] = useState<Kg | null>(null);
  const [doc, setDoc] = useState<{ path: string; text: string } | null>(null);
  const [err, setErr] = useState("");
  const body = useRef<HTMLDivElement>(null);
  const [path, anchor] = page.split("#");
  const view = !path || path === "index.md" ? "kg" : path === "_graph" ? "graph" : "file";
  const line = Number(anchor?.match(/^L(\d+)/)?.[1] || 0);

  useEffect(() => {
    setFiles([]); setKg(null);
    api.get<{ files: string[] }>(`${base}/code/tree`).then((d) => setFiles(d.files)).catch(() => setFiles([]));
    api.get<Kg>(`${base}/kg`).then(setKg).catch(() => setKg(null));
  }, [base]);
  useEffect(() => {
    setErr("");
    if (view !== "file") { setDoc(null); return; }
    api.get<{ path: string; text: string }>(`${base}/code?path=${enc(path)}`).then(setDoc).catch((e) => { setDoc(null); setErr(e.message); });
  }, [base, view, path]);
  useEffect(() => {
    if (!body.current) return;
    // scroll only the code panel (scrollIntoView would also scroll the page and hide the header)
    const el = line ? body.current.querySelector<HTMLElement>(`[data-line="${line}"]`) : null;
    const box = body.current;
    if (el && box.scrollHeight <= box.clientHeight) { el.scrollIntoView({ block: "center" }); return; }   // drawer: the panel itself doesn't scroll
    if (el) { box.scrollTop = el.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop - box.clientHeight / 3; return; }
    box.scrollTo(0, 0);
  }, [doc, line, view]);

  const tree = useMemo(() => buildTree(files), [files]);
  const lines = useMemo(() => (doc ? doc.text.replace(/\n$/, "").split("\n") : []), [doc]);

  return (
    <div className={"wiki" + (compact ? " compact" : "")}>
      <aside className="wiki-nav">
        <div className="wiki-repo">{repo}</div>
        <ul className="tree">
          <li><button className={"tree-page" + (view === "kg" ? " active" : "")} onClick={() => onNavigate("index.md")}>Knowledge graph</button></li>
          {kg?.graph?.html && <li><button className={"tree-page" + (view === "graph" ? " active" : "")} onClick={() => onNavigate("_graph")}>Code graph (Graphify)</button></li>}
        </ul>
        <div className="muted small code-files-head">Source files</div>
        <FileTree f={tree} current={view === "file" ? path : ""} onPick={onNavigate} />
      </aside>
      <article className={"wiki-body" + (view === "file" ? " code-body" : "")} ref={body}>
        <div className="crumbs muted small">{repo} / {view === "kg" ? "knowledge graph" : view === "graph" ? "code graph" : path}{line ? ` · line ${line}` : ""}</div>
        {err && <div className="error">{err}</div>}
        {view === "kg" && <KgOverview kg={kg} onNavigate={onNavigate} />}
        {view === "graph" && <iframe className="code-graph" title={`${repo} code graph`} src={`${base}/graph.html`} />}
        {view === "file" && doc && (
          <pre className="code-view"><code>{lines.map((l, i) => (
            <div key={i} data-line={i + 1} className={"code-line" + (i + 1 === line ? " hl" : "")}>
              <span className="ln">{i + 1}</span><span className="lc">{l || " "}</span>
            </div>
          ))}</code></pre>
        )}
      </article>
    </div>
  );
}

function EvLink({ ev, onNavigate, children }: { ev?: Ev[]; onNavigate: (p: string) => void; children: ReactNode }) {
  const e = ev?.[0];
  if (!e) return <>{children}</>;
  return <a href="#" title={`${e.file} ${e.lines || ""}`} onClick={(x) => { x.preventDefault(); onNavigate(evToPage(e)); }}>{children}</a>;
}

function KgOverview({ kg, onNavigate }: { kg: Kg | null; onNavigate: (p: string) => void }) {
  if (!kg) return <p className="muted">No knowledge graph for this repo.</p>;
  const nodes = kg.overlay?.nodes || [];
  const of = (t: KgNode["type"]) => nodes.filter((n) => n.type === t);
  const verdicts: Record<string, number> = {};
  for (const v of Object.values(kg.overlay?.seed_verdicts || {})) verdicts[v.verdict] = (verdicts[v.verdict] || 0) + 1;
  const routes = of("route"), calls = of("call"), queues = of("queue"), infra = of("infra");
  return (
    <div>
      <h1>Knowledge graph</h1>
      <p className="muted small">
        Graphify read the code without a model: {kg.graph ? <><b>{kg.graph.nodes}</b> functions, classes and files, <b>{kg.graph.edges}</b> links between them.</> : "no code graph."}
        {" "}The LLM walk started from <b>{kg.seeds?.seeds.length ?? 0}</b> seeds and added what the code graph can't hold: routes, outgoing calls, queues and hostnames.
        {Object.keys(verdicts).length > 0 && <> Seed verdicts: {Object.entries(verdicts).map(([k, v]) => `${v} ${k}`).join(", ")}.</>}
        {" "}Click any item to open the code at that line.
      </p>
      {of("service").map((s) => (
        <div key={s.id}>
          <h2>Service <EvLink ev={s.evidence} onNavigate={onNavigate}>{s.name}</EvLink></h2>
          <p className="small">{[s.language, s.framework, s.kind].filter(Boolean).join(" · ")}
            {s.hostnames?.length ? <> · hostnames {s.hostnames.map((h) => <code key={h}>{h}</code>)}</> : null}
            {s.ports?.length ? <> · ports {s.ports.map((p) => `${p.port}${p.role ? ` (${p.role})` : ""}`).join(", ")}</> : null}</p>
        </div>
      ))}
      <h2>Routes it serves ({routes.length})</h2>
      {routes.length ? <table><tbody>{routes.map((r) => (
        <tr key={r.id}><td><code>{r.method}</code></td><td><EvLink ev={r.evidence} onNavigate={onNavigate}>{r.path}</EvLink></td></tr>
      ))}</tbody></table> : <p className="muted small">None.</p>}
      <h2>Outgoing calls ({calls.length})</h2>
      {calls.length ? <table><tbody>{calls.map((c) => (
        <tr key={c.id}><td><code>{c.method}</code></td>
          <td><EvLink ev={c.evidence} onNavigate={onNavigate}>{c.calls_host ? `http://${c.calls_host}` : c.request_field ? `<${c.request_field}>` : ""}{c.path || ""}</EvLink></td>
          <td className="muted small">{c.url_source}{c.request_field ? ` · URL from request field ${c.request_field}` : ""}</td></tr>
      ))}</tbody></table> : <p className="muted small">None.</p>}
      {queues.length > 0 && <><h2>Queues ({queues.length})</h2><table><tbody>{queues.map((q) => (
        <tr key={q.id}><td>{q.direction}</td><td><EvLink ev={q.evidence} onNavigate={onNavigate}>{q.destination}</EvLink></td><td className="muted small">{q.exchange}</td></tr>
      ))}</tbody></table></>}
      {infra.length > 0 && <><h2>Infrastructure ({infra.length})</h2><table><tbody>{infra.map((n) => (
        <tr key={n.id}><td>{n.kind}</td><td><EvLink ev={n.evidence} onNavigate={onNavigate}>{n.name}</EvLink></td><td className="muted small">{n.technology}</td></tr>
      ))}</tbody></table></>}
    </div>
  );
}
