import { useState } from "react";
import { Payload } from "../api";

export function StatusPill({ status }: { status: string }) {
  return <span className={`pill s-${status.replace(/[^a-z-]/gi, "")}`}>{status}</span>;
}

export function shortId(id: string) {
  // "repo/name" -> name (repo)
  return id.includes("/") ? id.split("/").slice(1).join("/") : id.replace(/^external:/, "");
}

export function PayloadBox({ title, p, empty = "Not documented" }: { title: string; p: Payload; empty?: string }) {
  const [showFields, setShowFields] = useState(false);
  if (!p || p.status === "none") return <div className="payload"><div className="payload-h">{title}</div><div className="muted small">{p?.status === "none" ? "No body" : empty}</div></div>;
  const body = p.body === undefined || p.body === null ? null : JSON.stringify(p.body, null, 2);
  return (
    <div className="payload">
      <div className="payload-h">{title}
        {p.type_name && <code className="type">{p.type_name}</code>}
        <span className={`pill tiny s-${p.status}`}>{p.status}</span>
      </div>
      {body ? <pre className="json">{body}</pre> : <div className="muted small">No sample body ({p.status})</div>}
      {p.fields && p.fields.length > 0 && (
        <button className="link small" onClick={() => setShowFields(!showFields)}>{showFields ? "Hide" : "Show"} {p.fields.length} field types</button>
      )}
      {showFields && p.fields && (
        <table className="fields"><tbody>
          {p.fields.map((f) => <tr key={f.path}><td><code>{f.path}</code></td><td>{f.type}</td><td className="muted">{f.source}</td></tr>)}
        </tbody></table>
      )}
      {p.notes && p.notes.length > 0 && <ul className="notes">{p.notes.slice(0, 3).map((n, i) => <li key={i}>{n}</li>)}</ul>}
    </div>
  );
}
