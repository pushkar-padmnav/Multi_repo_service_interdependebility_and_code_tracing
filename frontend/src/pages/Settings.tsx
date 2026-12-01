import { useEffect, useState } from "react";
import { api, Settings as S } from "../api";

export default function Settings() {
  const [s, setS] = useState<S | null>(null);
  const [model, setModel] = useState("");
  const [key, setKey] = useState("");
  const [replacing, setReplacing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(""); const [err, setErr] = useState("");
  const load = (x: S) => { setS(x); setModel(x.own_model || (x.provider === "anthropic" ? x.model : x.default_model)); };
  useEffect(() => { api.get<S>("/api/settings").then(load).catch((e) => setErr(e.message)); }, []);

  const save = async () => {
    setBusy(true); setErr(""); setMsg("");
    try {
      const r = await api.put<S>("/api/settings/llm", { model, api_key: key.trim() || null });
      load(r); setKey(""); setReplacing(false);
      setMsg(r.warning ? "" : key.trim() ? "Saved. Anthropic accepted the key." : "Saved.");
      if (r.warning) setErr(r.warning);
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const removeKey = async () => {
    if (!window.confirm("Remove your saved API key? Traces will then use the server's key, if it has one.")) return;
    setBusy(true); setErr(""); setMsg("");
    try { load(await api.del<S>("/api/settings/llm/key")); setMsg("Your key was removed."); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  if (!s) return <div className="page">{err ? <div className="error">{err}</div> : <span className="muted">Loading…</span>}</div>;
  const hasOwn = !!s.own_key_last4;

  return (
    <div className="page settings">
      <h1>Settings</h1>
      <div className="card">
        <h2>Model</h2>
        <p className="muted small">The model OpenWiki and the interdependency service use for your traces. Only Claude models are available for now.</p>
        <div className="model-opts">
          {s.models.map((m) => (
            <label key={m.id} className={"option" + (model === m.id ? " picked" : "")}>
              <input type="radio" name="model" checked={model === m.id} onChange={() => setModel(m.id)} />
              <div><b>{m.label}</b> <code>{m.id}</code><div className="muted small">{m.note}</div></div>
            </label>
          ))}
        </div>
      </div>
      <div className="card">
        <h2>Anthropic API key</h2>
        <p className="muted small">Stored encrypted on this server and only used for your traces. It is never shown again after you save it.</p>
        {hasOwn && !replacing ? (
          <div className="row wrap">
            <span>Your key is saved: <code>sk-ant-…{s.own_key_last4}</code></span>
            <div className="spacer" />
            <button className="ghost small" onClick={() => setReplacing(true)}>Replace</button>
            <button className="ghost small danger" disabled={busy} onClick={removeKey}>Remove</button>
          </div>
        ) : (
          <>
            {!hasOwn && <p className="small">{s.key_source === "server" ? "No key of your own yet: traces use the server's key from .env." : <span className="warn-text">No API key yet. Add one to run full traces.</span>}</p>}
            <input type="password" autoComplete="off" placeholder="sk-ant-..." value={key} onChange={(e) => setKey(e.target.value)} />
            {replacing && <button className="link small" onClick={() => { setReplacing(false); setKey(""); }}>Keep the current key</button>}
          </>
        )}
      </div>
      <div className="row">
        <button className="primary" disabled={busy || (!key.trim() && model === (s.own_model || ""))} onClick={save}>{busy ? "Checking…" : "Save"}</button>
        {msg && <span className="ok">{msg}</span>}
      </div>
      {err && <div className="error">{err}</div>}
      <p className="muted small">Now running with <b>{s.provider}:{s.model}</b> using {s.key_source === "yours" ? "your key" : s.key_source === "server" ? "the server's key" : "no key"}.</p>
    </div>
  );
}
