import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, Project, TraceInfo, View } from "../api";
import Sources from "../components/Sources";
import TracePanel from "../components/TracePanel";
import ServiceView from "../components/ServiceView";
import ReviewList from "../components/ReviewList";
import RepoView from "../components/RepoView";
import { EngineContext } from "../components/DocBrowser";

const TABS = [["sources", "Sources"], ["trace", "Trace"], ["services", "Service view"], ["review", "Needs confirmation"], ["repos", "Repo view"]] as const;

export default function ProjectPage() {
  const pid = Number(useParams().pid);
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "sources";
  const nav = useNavigate();
  const [project, setProject] = useState<Project | null>(null);
  const [trace, setTrace] = useState<TraceInfo | null>(null);
  const [view, setView] = useState<View | null>(null);
  const [err, setErr] = useState("");
  const [renaming, setRenaming] = useState(false);
  const [name, setName] = useState("");

  const loadProject = useCallback(() => api.get<Project>(`/api/projects/${pid}`).then((p) => { setProject(p); setName(p.name); }).catch((e) => setErr(e.message)), [pid]);
  const loadTraces = useCallback(async () => {
    const ts = await api.get<TraceInfo[]>(`/api/projects/${pid}/traces`);
    const latestDone = ts.find((t) => t.status === "done");
    setTrace(ts[0] || null);
    if (latestDone) setView(await api.get<View>(`/api/traces/${latestDone.id}/view`));
    else setView(null);
    return ts[0];
  }, [pid]);
  const viewTraceId = useCallback(async () => {
    const ts = await api.get<TraceInfo[]>(`/api/projects/${pid}/traces`);
    return ts.find((t) => t.status === "done")?.id;
  }, [pid]);
  const [doneId, setDoneId] = useState<number | undefined>();
  const refresh = useCallback(async () => { await loadProject(); await loadTraces(); setDoneId(await viewTraceId()); }, [loadProject, loadTraces, viewTraceId]);
  useEffect(() => { refresh().catch((e) => setErr(e.message)); }, [refresh]);

  const setTab = (t: string, extra: Record<string, string> = {}) => setSp({ tab: t, ...extra });
  const rename = async () => { await api.patch(`/api/projects/${pid}`, { name }); setRenaming(false); loadProject(); };
  const remove = async () => {
    if (!window.confirm(`Delete project "${project?.name}" and its repos?`)) return;
    await api.del(`/api/projects/${pid}`); nav("/");
  };
  if (err) return <div className="page"><div className="error">{err}</div></div>;
  if (!project) return <div className="page muted">Loading…</div>;
  const reviewOpen = view?.summary.review_open || 0;

  return (
    <EngineContext.Provider value={view?.engine || "openwiki"}>
    <div className="page wide">
      <div className="project-head">
        <button className="ghost small" onClick={() => nav("/")}>← Projects</button>
        {renaming ? (
          <span className="row"><input value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && rename()} autoFocus />
            <button className="primary small" onClick={rename}>Save</button><button className="ghost small" onClick={() => setRenaming(false)}>Cancel</button></span>
        ) : (
          <h1 onDoubleClick={() => setRenaming(true)}>{project.name}</h1>
        )}
        <div className="spacer" />
        {!renaming && <button className="ghost small" onClick={() => setRenaming(true)}>Rename</button>}
        <button className="ghost small danger" onClick={remove}>Delete</button>
      </div>
      <nav className="tabs">
        {TABS.map(([k, label]) => (
          <button key={k} className={tab === k ? "active" : ""} onClick={() => setTab(k)}>
            {label}{k === "review" && reviewOpen > 0 && <span className="badge">{reviewOpen}</span>}
          </button>
        ))}
      </nav>
      {tab === "sources" && <Sources project={project} onChange={loadProject} onTrace={() => setTab("trace")} />}
      {tab === "trace" && <TracePanel pid={pid} trace={trace} hasRepos={(project.repos || []).length > 0} hasDemoRepos={(project.repos || []).some((r) => r.source_type === "demo")} onFinished={refresh} onOpen={() => setTab("services")} />}
      {tab === "services" && (view && doneId ? <ServiceView traceId={doneId} view={view} onOpenRepo={(repo, page) => setTab("repos", { repo, page })} onReview={() => setTab("review")} /> : <Empty />)}
      {tab === "review" && (view && doneId ? <ReviewList traceId={doneId} view={view} onChanged={async () => { await loadTraces(); }} onOpenRepo={(repo, page) => setTab("repos", { repo, page })} /> : <Empty />)}
      {tab === "repos" && (view && doneId ? <RepoView traceId={doneId} repos={view.repos} repo={sp.get("repo") || view.repos[0]} page={sp.get("page") || "index.md"}
        onNavigate={(repo, page) => setTab("repos", { repo, page })} /> : <Empty />)}
    </div>
    </EngineContext.Provider>
  );
}

function Empty() {
  return <div className="card empty">No finished trace yet. Add repos under <b>Sources</b>, then press <b>Trace project</b>.</div>;
}
