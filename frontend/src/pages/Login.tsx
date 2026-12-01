import { FormEvent, useEffect, useState } from "react";
import { api, User } from "../api";

export default function Login({ onLogin }: { onLogin: (u: User) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setU] = useState("");
  const [password, setP] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [allowSignup, setAllow] = useState(true);
  useEffect(() => { api.get<{ allow_signup: boolean }>("/api/auth/config").then((c) => setAllow(c.allow_signup)).catch(() => {}); }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault(); setErr(""); setBusy(true);
    try { onLogin(await api.post<User>(`/api/auth/${mode}`, { username, password })); }
    catch (x) { setErr((x as Error).message); }
    finally { setBusy(false); }
  };
  return (
    <div className="login-wrap">
      <form className="card login" onSubmit={submit}>
        <div className="brand big"><span className="logo">⟐</span> MultiRepo Interdependency</div>
        <p className="muted">Trace how services call each other across repositories.</p>
        <label>Username<input autoFocus value={username} onChange={(e) => setU(e.target.value)} autoComplete="username" required minLength={3} /></label>
        <label>Password<input type="password" value={password} onChange={(e) => setP(e.target.value)}
          autoComplete={mode === "login" ? "current-password" : "new-password"} required minLength={8} /></label>
        {err && <div className="error">{err}</div>}
        <button className="primary" disabled={busy}>{mode === "login" ? "Sign in" : "Create account"}</button>
        {allowSignup && (
          <button type="button" className="link" onClick={() => { setMode(mode === "login" ? "register" : "login"); setErr(""); }}>
            {mode === "login" ? "New here? Create an account" : "Have an account? Sign in"}
          </button>
        )}
      </form>
    </div>
  );
}
