import { useEffect, useState } from "react";
import { Navigate, Route, Routes, useNavigate, Link } from "react-router-dom";
import { api, User } from "./api";
import Login from "./pages/Login";
import Projects from "./pages/Projects";
import ProjectPage from "./pages/ProjectPage";
import Settings from "./pages/Settings";

export default function App() {
  const [user, setUser] = useState<User | null | undefined>(undefined);
  const nav = useNavigate();
  useEffect(() => { api.get<User>("/api/auth/me").then(setUser).catch(() => setUser(null)); }, []);
  if (user === undefined) return <div className="center muted">Loading…</div>;
  if (!user) return (
    <Routes><Route path="*" element={<Login onLogin={(u) => { setUser(u); nav("/"); }} />} /></Routes>
  );
  const logout = async () => { await api.post("/api/auth/logout"); setUser(null); nav("/"); };
  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand"><span className="logo">⟐</span> MultiRepo Interdependency</Link>
        <div className="spacer" />
        <Link to="/settings" className="small">Settings</Link>
        <span className="muted small">{user.username}</span>
        <button className="ghost small" onClick={logout}>Sign out</button>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Projects />} />
          <Route path="/projects/:pid" element={<ProjectPage />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </main>
    </div>
  );
}
