import WikiBrowser from "./WikiBrowser";

export default function RepoView({ traceId, repos, repo, page, onNavigate }:
  { traceId: number; repos: string[]; repo: string; page: string; onNavigate: (repo: string, page: string) => void }) {
  return (
    <div className="repo-view">
      <div className="repo-tabs">
        {repos.map((r) => <button key={r} className={r === repo ? "active" : ""} onClick={() => onNavigate(r, "index.md")}>{r}</button>)}
      </div>
      {repo && <WikiBrowser traceId={traceId} repo={repo} page={page} onNavigate={(p) => onNavigate(repo, p)} />}
    </div>
  );
}
