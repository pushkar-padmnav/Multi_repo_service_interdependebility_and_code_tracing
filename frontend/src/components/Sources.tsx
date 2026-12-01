import { useRef, useState } from "react";
import { api, Project } from "../api";
import { StatusPill } from "./bits";

export default function Sources({ project, onChange, onTrace }: { project: Project; onChange: () => void; onTrace: () => void }) {
  const [links, setLinks] = useState("");
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const addLinks = async () => {
    setErr(""); setMsg(""); setBusy("links");
    try {
      const r = await api.post<{ added: string[]; rejected: string[] }>(`/api/projects/${project.id}/repos/github`, { urls: links.split(/\s+/) });
      setMsg(`Added ${r.added.length} link${r.added.length === 1 ? "" : "s"}` + (r.rejected.length ? `. Not GitHub repo links: ${r.rejected.join(", ")}` : ""));
      setLinks(""); onChange();
    } catch (e) { setErr((e as Error).message); } finally { setBusy(""); }
  };
  const upload = async (files: FileList | null) => {
    if (!files || !files.length) return;
    setErr(""); setMsg(""); setBusy("upload");
    const fd = new FormData();
    Array.from(files).forEach((f) => fd.append("files", f));
    try { const r = await api.post<{ added: string[] }>(`/api/projects/${project.id}/repos/upload`, fd); setMsg(`Uploaded ${r.added.join(", ")}`); onChange(); }
    catch (e) { setErr((e as Error).message); } finally { setBusy(""); if (fileRef.current) fileRef.current.value = ""; }
  };
  const remove = async (rid: number) => { await api.del(`/api/projects/${project.id}/repos/${rid}`); onChange(); };
  const repos = project.repos || [];

  return (
    <div className="grid2">
      <div className="card">
        <h2>Add repositories</h2>
        <h3>Upload</h3>
        <p className="muted small">One .zip per repository. Select several at once. If a zip already contains an <code>openwiki/</code> folder, it can be reused.</p>
        <div className="drop" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); upload(e.dataTransfer.files); }}
          onClick={() => fileRef.current?.click()}>
          {busy === "upload" ? "Uploading…" : "Drop .zip files here, or click to choose"}
          <input ref={fileRef} type="file" accept=".zip" multiple hidden onChange={(e) => upload(e.target.files)} />
        </div>
        <h3>GitHub links</h3>
        <textarea rows={4} placeholder={"https://github.com/org/repo-one\nhttps://github.com/org/repo-two"} value={links} onChange={(e) => setLinks(e.target.value)} />
        <button className="primary" disabled={!links.trim() || busy === "links"} onClick={addLinks}>Add links</button>
        {msg && <div className="ok">{msg}</div>}
        {err && <div className="error">{err}</div>}
      </div>
      <div className="card">
        <div className="row"><h2>Repositories ({repos.length})</h2><div className="spacer" />
          <button className="primary" disabled={!repos.length} onClick={onTrace}>Trace project →</button></div>
        {!repos.length && <p className="muted">No repositories yet.</p>}
        <table className="list"><tbody>
          {repos.map((r) => (
            <tr key={r.id}>
              <td><b>{r.name}</b><div className="muted small">{r.source_type === "upload" ? `uploaded ${r.source}` : r.source}</div>
                {r.error && <div className="error small">{r.error}</div>}</td>
              <td><StatusPill status={r.status} /></td>
              <td><button className="ghost small danger" onClick={() => remove(r.id)}>Remove</button></td>
            </tr>
          ))}
        </tbody></table>
      </div>
    </div>
  );
}
