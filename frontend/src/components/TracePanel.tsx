import { useEffect, useRef, useState } from "react";
import { api, TraceInfo } from "../api";

type RunSettings = { provider: string; model: string; framework: string; api_key_set: boolean | null; langsmith: boolean; langsmith_project: string };
import { StatusPill } from "./bits";

const STEPS = ["Fetch repos", "OpenWiki per repo", "Workspace", "Skill 1: services & URLs", "Skill 2: payload samples", "Skill 3: service map", "Skill 4: verification", "Save"];

export default function TracePanel({ pid, trace, hasRepos, onFinished, onOpen }:
  { pid: number; trace: TraceInfo | null; hasRepos: boolean; onFinished: () => void; onOpen: () => void }) {
  const [t, setT] = useState<TraceInfo | null>(trace);
  const [mode, setMode] = useState<"real" | "demo">("real");
  const [reuse, setReuse] = useState(true);
  const [err, setErr] = useState("");
  const logRef = useRef<HTMLPreElement>(null);
  const [cfg, setCfg] = useState<RunSettings | null>(null);
  useEffect(() => { api.get<RunSettings>("/api/settings").then(setCfg).catch(() => {}); }, []);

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
    try { const n = await api.post<TraceInfo>(`/api/projects/${pid}/trace`, { mode, reuse_wikis: reuse }); setT({ ...n, log: "" }); }
    catch (e) { setErr((e as Error).message); }
  };
  const running = t && (t.status === "running" || t.status === "queued");
  const stepNo = t ? parseInt(t.step) || 0 : 0;
  return (
    <div className="card">
      <div className="row wrap">
        <button className="primary big" disabled={!!running || (mode === "real" && !hasRepos)} onClick={start}>
          {running ? "Tracing…" : "Trace project"}
        </button>
        <label className="inline"><input type="radio" checked={mode === "real"} onChange={() => setMode("real")} /> Full run (OpenWiki + 4 skills)</label>
        <label className="inline"><input type="radio" checked={mode === "demo"} onChange={() => setMode("demo")} /> Demo data (instant, no model calls)</label>
        {mode === "real" && <label className="inline"><input type="checkbox" checked={reuse} onChange={(e) => setReuse(e.target.checked)} /> Reuse existing wikis</label>}
      </div>
      {cfg && mode === "real" && (
        <div className="muted small run-cfg">
          Runs with {cfg.framework} · model <b>{cfg.provider}:{cfg.model}</b>
          {cfg.api_key_set === false && <span className="warn-text"> · no API key set in .env</span>}
          {" · "}LangSmith tracing {cfg.langsmith ? <b>on ({cfg.langsmith_project})</b> : "off"}
        </div>
      )}
      {err && <div className="error">{err}</div>}
      {t && (
        <>
          <div className="row trace-status"><StatusPill status={t.status} /><b>{t.step}</b><span className="muted small">trace #{t.id} · {t.mode}</span>
            <div className="spacer" />{t.status === "done" && <button className="primary small" onClick={onOpen}>Open service view →</button>}</div>
          <div className="progress"><div style={{ width: `${t.progress}%` }} className={t.status === "failed" ? "bad" : ""} /></div>
          {t.mode === "real" && (
            <ol className="steps">{STEPS.map((s, i) => (
              <li key={s} className={t.status === "done" || i + 1 < stepNo ? "done" : i + 1 === stepNo ? (t.status === "failed" ? "failed" : "now") : ""}>{s}</li>
            ))}</ol>
          )}
          <pre className="log" ref={logRef}>{t.log || "Waiting for the first step…"}</pre>
        </>
      )}
    </div>
  );
}
