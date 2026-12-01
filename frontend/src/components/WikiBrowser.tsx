import { Children, isValidElement, ReactNode, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api, WikiNode } from "../api";

function slug(s: string) {
  return s.toLowerCase().replace(/<[^>]+>/g, "").replace(/[^\w\s-]/g, "").trim().replace(/\s+/g, "-");
}
function textOf(n: ReactNode): string {
  return Children.toArray(n).map((c) => (typeof c === "string" || typeof c === "number") ? String(c) : isValidElement(c) ? textOf((c.props as { children?: ReactNode }).children) : "").join("");
}
function resolve(current: string, href: string) {
  // returns a wiki-relative page path (with #anchor) or null for non-wiki links
  if (/^(https?:|mailto:|repo:)/.test(href)) return null;
  if (href.startsWith("#")) return current.split("#")[0] + href;
  let [p, anchor] = href.split("#");
  if (p.startsWith("/openwiki/")) p = p.slice("/openwiki/".length);
  else if (p.startsWith("openwiki/")) p = p.slice("openwiki/".length);
  else if (!p.startsWith("/")) {
    const base = current.split("#")[0].split("/").slice(0, -1);
    for (const part of p.split("/")) { if (part === "..") base.pop(); else if (part && part !== ".") base.push(part); }
    p = base.join("/");
  } else return null;
  if (!p.endsWith(".md")) p = p.replace(/\/$/, "") + (p ? "/index.md" : "index.md");
  return p + (anchor ? "#" + anchor : "");
}

export function WikiTree({ nodes, current, onPick }: { nodes: WikiNode[]; current: string; onPick: (p: string) => void }) {
  return (
    <ul className="tree">
      {nodes.map((n) => n.type === "page" ? (
        <li key={n.path}><button className={"tree-page" + (current.split("#")[0] === n.path ? " active" : "")} onClick={() => onPick(n.path)}>{n.title}</button></li>
      ) : (
        <li key={n.path}><details open={current.startsWith(n.path)}><summary>{n.title}</summary>
          <WikiTree nodes={n.children || []} current={current} onPick={onPick} /></details></li>
      ))}
    </ul>
  );
}

export default function WikiBrowser({ traceId, repo, page, onNavigate, compact }:
  { traceId: number; repo: string; page: string; onNavigate: (page: string) => void; compact?: boolean }) {
  const [tree, setTree] = useState<WikiNode[]>([]);
  const [doc, setDoc] = useState<{ path: string; title: string; markdown: string } | null>(null);
  const [err, setErr] = useState("");
  const body = useRef<HTMLDivElement>(null);

  useEffect(() => { api.get<WikiNode[]>(`/api/traces/${traceId}/repos/${encodeURIComponent(repo)}/wiki/tree`).then(setTree).catch((e) => setErr(e.message)); }, [traceId, repo]);
  useEffect(() => {
    setErr("");
    const path = page.split("#")[0] || "index.md";
    api.get<{ path: string; title: string; markdown: string }>(`/api/traces/${traceId}/repos/${encodeURIComponent(repo)}/wiki/page?path=${encodeURIComponent(path)}`)
      .then((d) => { setDoc(d); })
      .catch((e) => { setDoc(null); setErr(e.message); });
  }, [traceId, repo, page]);
  useEffect(() => {
    const a = page.split("#")[1];
    if (!body.current) return;
    if (a) { const el = body.current.querySelector(`[id="${CSS.escape(slug(decodeURIComponent(a)))}"]`) || body.current.querySelector(`[id="${CSS.escape(a)}"]`); if (el) { el.scrollIntoView({ block: "start" }); (el as HTMLElement).classList.add("flash"); return; } }
    body.current.scrollTo(0, 0);
  }, [doc, page]);

  const H = (Tag: "h1" | "h2" | "h3" | "h4") => ({ children }: { children?: ReactNode }) => <Tag id={slug(textOf(children))}>{children}</Tag>;
  const crumbs = (doc?.path || page).split("#")[0].split("/");
  return (
    <div className={"wiki" + (compact ? " compact" : "")}>
      <aside className="wiki-nav">
        <div className="wiki-repo">{repo}</div>
        <WikiTree nodes={tree} current={doc?.path || page} onPick={onNavigate} />
      </aside>
      <article className="wiki-body" ref={body}>
        <div className="crumbs muted small">{repo} / openwiki / {crumbs.join(" / ")}</div>
        {err && <div className="error">{err}</div>}
        {doc && (
          <ReactMarkdown remarkPlugins={[remarkGfm]} components={{
            h1: H("h1"), h2: H("h2"), h3: H("h3"), h4: H("h4"),
            a: ({ href, children }) => {
              const target = href ? resolve(doc.path, href) : null;
              if (!href) return <span>{children}</span>;
              if (target) return <a href="#" onClick={(e) => { e.preventDefault(); onNavigate(target); }}>{children}</a>;
              if (href.startsWith("repo:")) return <code title="Source location (not included in the wiki)">{children}</code>;
              return <a href={href} target="_blank" rel="noreferrer">{children}</a>;
            },
          }}>{doc.markdown}</ReactMarkdown>
        )}
      </article>
    </div>
  );
}
