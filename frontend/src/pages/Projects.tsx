import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, Project } from "../api";
import { StatusPill } from "../components/bits";

export default function Projects() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [err, setErr] = useState("");
  const load = () => api.get<Project[]>("/api/projects").then(setProjects).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  const create = async () => {
    if (!name.trim()) return;
    try { await api.post("/api/projects", { name }); setName(""); setCreating(false); load(); }
    catch (e) { setErr((e as Error).message); }
  };
  return (
    <div className="page">
      <h1>Projects</h1>
      {err && <div className="error">{err}</div>}
      <div className="tiles">
        {projects.map((p) => (
          <Link key={p.id} to={`/projects/${p.id}`} className="tile">
            <div className="tile-icon">▦</div>
            <div className="tile-name">{p.name}</div>
            <div className="muted small">{p.repo_count} repo{p.repo_count === 1 ? "" : "s"}</div>
            {p.last_trace && <StatusPill status={p.last_trace.status} />}
          </Link>
        ))}
        {creating ? (
          <div className="tile new">
            <input autoFocus placeholder="Project name" value={name} onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") create(); if (e.key === "Escape") setCreating(false); }} />
            <div className="row"><button className="primary small" onClick={create}>Create</button>
              <button className="ghost small" onClick={() => setCreating(false)}>Cancel</button></div>
          </div>
        ) : (
          <button className="tile new" onClick={() => setCreating(true)}>
            <div className="tile-icon">＋</div><div className="tile-name">New project</div>
          </button>
        )}
      </div>
    </div>
  );
}
