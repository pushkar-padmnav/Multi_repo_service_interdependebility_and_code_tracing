import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, Settings as RunSettings, TraceInfo } from "../api";
import { StatusPill } from "./bits";

const STEPS = ["Fetch repos", "OpenWiki per repo", "Workspace", "Find services & URLs", "Sample payloads", "Map services", "Verify map", "Save"];
const GRAPHIFY_STEPS = ["Fetch repos", "Code graphs (Graphify)", "Seeds", "Walk the graphs", "Service inventory", "Sample payloads", "Map services", "Verify map", "Save"];

export default function TracePanel({ pid, trace, hasRepos, hasDemoRepos = false, onFinished, onOpen }:
  { pid: number; trace: TraceInfo | null; hasRepos: boolean; hasDemoRepos?: boolean; onFinished: () => void; onOpen: () => void }) {
  const [t, setT] = useState<TraceInfo | null>(trace);
  const [mode, setMode] = useState<"real" | "demo">("real");
  const [reuse, setReuse] = useState(true);
  const [engine, setEngine] = useState<"openwiki" | "graphify">(trace?.mode?.startsWith("graphify") ? "graphify" : "openwiki");
  const [err, setErr] = useState("");
  const logRef = useRef<HTMLPreElement>(null);
  const [cfg, setCfg] = useState<RunSettings | null>(null);
  useEffect(() => { api.get<RunSettings>("/api/settings").then(setCfg).catch(() => {}); }, []);
  useEffect(() => { if (trace?.mode) setEngine(trace.mode.startsWith("graphify") ? "graphify" : "openwiki"); }, [trace?.mode]);

  useEffect(() => { if (trace) api.get<TraceInfo>(`/api/traces/${trace.id}`).then(setT); else setT(null); }, [trace?.id]);
  useEffect(() => {
    if (!t || (t.status !== "running" && t.status !== "queued")) return;
    const h = setInterval(async () => {
      const n = await api.get<TraceInfo>(`/api/traces/${t.id}`);
      setT(n);
      if (n.status === "done" || n.status === "failed") { clearInterval(h); onFinished(); }
    }, 2000);
    return () => clearInterval(h);
  }, [t?.id, t?.status]);
  useEffect(() => { logRef.current?.scrollTo(0, logRef.current.scrollHeight); }, [t?.log]);

  const start = async () => {
    setErr("");
    try { const n = await api.post<TraceInfo>(`/api/projects/${pid}/trace`, { mode, engine, reuse_wikis: reuse }); setT({ ...n, log: "" }); }
    catch (e) { setErr((e as Error).message); }
  };
  const running = t && (t.status === "running" || t.status === "queued");
  const stepNo = t ? parseInt(t.step) || 0 : 0;
  return (
    <div className="card">
      <div className="row wrap engine-pick">
        <label className="inline" htmlFor="engine">Engine</label>
        <select id="engine" className="engine-select" value={engine} disabled={!!running} onChange={(e) => setEngine(e.target.value as "openwiki" | "graphify")}>
          <option value="openwiki">OpenWiki</option>
          <option value="graphify">Graphify</option>
        </select>
        <span className="muted small">{engine === "graphify"
          ? "No wiki: a code graph per repo, and an LLM walk writes routes, calls and queues into it."
          : "A wiki per repo, then the 4 skills read the wikis."}</span>
      </div>
      <div className="row wrap">
        <button className="primary big" disabled={!!running || (mode === "real" && !hasRepos)} onClick={start}>
          {running ? "Tracing…" : "Trace project"}
        </button>
        <label className="inline"><input type="radio" checked={mode === "real"} onChange={() => setMode("real")} /> Full run ({engine === "graphify" ? "Graphify" : "OpenWiki"} + interdependency service)</label>
        <label className="inline"><input type="radio" checked={mode === "demo"} onChange={() => setMode("demo")} /> Demo data (instant, no model calls)</label>
        {mode === "real" && engine === "openwiki" && <label className="inline"><input type="checkbox" checked={reuse} onChange={(e) => setReuse(e.target.checked)} /> Reuse existing wikis</label>}
      </div>
      {cfg && mode === "real" && (
        <div className="muted small run-cfg">
          Runs with {cfg.framework} · model <b>{cfg.provider}:{cfg.model}</b>
          {cfg.key_source === "yours" ? " · your API key" : cfg.key_source === "server" ? " · server API key" : <span className="warn-text"> · no API key</span>}
          {" · "}<Link to="/settings">change model or key</Link>
          {" · "}LangSmith tracing {cfg.langsmith ? <b>on ({cfg.langsmith_project})</b> : "off"}
        </div>
      )}
      {mode === "real" && engine === "openwiki" && hasDemoRepos && (
        <div className={reuse ? "muted small" : "warn-text small"}>
          {reuse
            ? "Built-in demo repos have no source code: their stored wikis are reused and the interdependency service runs with your model."
            : "Built-in demo repos have no source code, so their wikis cannot be regenerated. Tick 'Reuse existing wikis' or they will fail."}
        </div>
      )}
      {err && <div className="error">{err}</div>}
      {t && (
        <>
          <div className="row trace-status"><StatusPill status={t.status} /><b>{t.step}</b><span className="muted small">trace #{t.id} · {t.mode}</span>
            <div className="spacer" />{t.status === "done" && <button className="primary small" onClick={onOpen}>Open service view →</button>}</div>
          <div className="progress"><div style={{ width: `${t.progress}%` }} className={t.status === "failed" ? "bad" : ""} /></div>
          {(t.mode === "real" || t.mode === "graphify") && (
            <ol className="steps">{(t.mode === "graphify" ? GRAPHIFY_STEPS : STEPS).map((s, i) => (
              <li key={s} className={t.status === "done" || i + 1 < stepNo ? "done" : i + 1 === stepNo ? (t.status === "failed" ? "failed" : "now") : ""}>{s}</li>
            ))}</ol>
          )}
          <pre className="log" ref={logRef}>{t.log || "Waiting for the first step…"}</pre>
        </>
      )}
    </div>
  );
}
