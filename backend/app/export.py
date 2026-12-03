"""'Download for LLM': one zip per finished trace, with the human review decisions applied.

llm-context.md        one self-contained markdown file (services, every relation with payload samples, flows)
README.md             which file answers which question
graph.reviewed.json   the service graph with the review decisions applied
services.json, payloads/<repo>/payloads.json, service-map.md, verification.json   raw outputs of the run
wikis/<repo>/...      the OpenWiki wikis (without "Open questions" sections)
"""
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from .wiki import OPEN_Q_FILE, strip_open_questions

STATE_LABEL = {"confirmed": "confirmed (automatic)", "needs_review": "needs review", "confirmed_by_you": "confirmed by a reviewer",
               "changed": "changed by a reviewer", "removed": "removed by a reviewer (not a real dependency)"}


def _short(sid):
    return sid.split("/", 1)[1] if sid and "/" in sid else (sid or "?")


def _call_text(method, target, path):
    """'GET http://orders/orders/{id}' from the caller's method, target URL and path."""
    target, path = target or "", path or ""
    if target == "runtime": target = "(URL given at runtime) "
    url = target if path and target.endswith(path) else target + path
    return f"{method or ''} {url}".strip()


def _body(p, limit=1800):
    if not p or p.get("status") == "none" or p.get("body") is None: return None
    s = json.dumps(p["body"], indent=1, ensure_ascii=False)
    return s if len(s) <= limit else s[:limit] + "\n… (truncated; see payloads/)"


def _json_block(title, p):
    b = _body(p)
    if not b: return ""
    t = f" `{p['type_name']}`" if p.get("type_name") else ""
    return f"\n*{title}*{t}:\n```json\n{b}\n```\n"


def reviewed_graph(view: dict) -> dict:
    return {
        "nodes": [{k: n.get(k) for k in ("id", "repo", "name", "kind", "language", "framework", "hostnames", "ports", "messaging")}
                  for n in view["nodes"]],
        "edges": [{"from": e["from"], "to": e["to"], "type": e["type"], "status": e["status"],
                   "calls": [{k: c.get(k) for k in ("method", "caller_target", "caller_path", "endpoint", "status", "decided")}
                             for c in e["calls"]]} for e in view["edges"]],
        "removed_by_review": [{k: r[k] for k in ("from", "original_to", "method", "target", "path", "original_endpoint")}
                              for r in view["relations"] if r["state"] == "removed"],
        "flows": view.get("flows", []),
    }


def llm_context(view: dict, project: str, trace_id: int) -> str:
    nodes = {n["id"]: n for n in view["nodes"]}
    rel_by_key = {r["key"]: r for r in view["relations"]}
    L = [f"# Service interdependency: {project}", "",
         f"Trace #{trace_id}, exported {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Built from the OpenWiki wikis of "
         f"{len(view.get('repos') or [])} repos ({', '.join(view.get('repos') or [])}). Human review decisions are already applied.",
         "", f"{view['summary']['services']} services, {view['summary']['edges']} service-to-service links, "
             f"{len(view['relations'])} individual calls.", "",
         "Status words: *proven* = the caller's URL/host and the callee's endpoint both match in the wikis; *likely* = matched "
         "on weaker evidence; *candidate* = a guess. Review state says whether a person confirmed or changed the link.", "",
         "## Services", "", "| Service | Repo | Kind | Language / framework | Hostnames | Ports |", "|---|---|---|---|---|---|"]
    for n in view["nodes"]:
        L.append(f"| {n['name']} (`{n['id']}`) | {n.get('repo') or ''} | {n.get('kind') or ''} | "
                 f"{' / '.join(x for x in (n.get('language'), n.get('framework')) if x)} | "
                 f"{', '.join(n.get('hostnames') or []) or '-'} | {', '.join(str(p.get('port')) for p in n.get('ports') or []) or '-'} |")
    L += ["", "## Dependency graph", "", "```"]
    for e in view["edges"]:
        L.append(f"{_short(e['from'])} --{e['type']}{' (' + e['status'] + ')' if e['status'] else ''}--> {_short(e['to'])}")
    L += ["```", "", "## Relations (every call, grouped by caller → callee)", ""]
    for e in view["edges"]:
        L.append(f"### {_short(e['from'])} → {_short(e['to'])} ({e['type']}, {len(e['calls'])} call{'s' if len(e['calls']) != 1 else ''})")
        for c in e["calls"]:
            r = rel_by_key.get(c["key"], {})
            call = f"`{_call_text(c.get('method'), c.get('caller_target'), c.get('caller_path'))}`"
            L.append(f"\n- {call} → **{c.get('endpoint') or '?'}** — {c.get('status') or 'unknown'}; "
                     f"review: {STATE_LABEL.get(r.get('state'), 'n/a')}"
                     + (f" (was {_short(r['original_to'])} {r.get('original_endpoint') or ''})" if r.get("state") == "changed" else "")
                     + (f"; note: {c['decided'].get('note')}" if c.get("decided") and c["decided"].get("note") else ""))
            if c.get("reason"): L.append(f"  - why: {c['reason']}")
            ev = [x.get("page") for x in (c.get("evidence") or []) if x.get("page")]
            if ev: L.append(f"  - evidence: {', '.join(ev[:4])}")
            p = c.get("payload") or {}
            blocks = (_json_block("message published", p.get("message_sent")) + _json_block("message consumed", p.get("message_received"))
                      if e["type"] == "queue" else
                      _json_block("caller sends", p.get("sends")) + _json_block("callee returns", p.get("returns")))
            if blocks: L.append("\n".join("  " + x if x else x for x in blocks.splitlines()))
        L.append("")
    removed = [r for r in view["relations"] if r["state"] == "removed"]
    if removed:
        L += ["## Removed by review (not real dependencies)", ""]
        L += [f"- {_short(r['from'])} `{_call_text(r.get('method'), r.get('target'), r.get('path'))}` (was mapped to "
              f"{_short(r['original_to'])} {r.get('original_endpoint') or ''})" for r in removed] + [""]
    if view.get("flows"):
        L += ["## Multi-service flows", ""]
        for f in view["flows"]:
            L.append(f"### {f['name']}" + (f" (entry: {f['entry']})" if f.get("entry") else ""))
            L += [f"{i}. {s}" for i, s in enumerate(f.get("steps") or [], 1)] + [""]
    L += ["## Endpoints served", ""]
    for n in view["nodes"]:
        if not n.get("serves"): continue
        L.append(f"- **{n['name']}**: " + ", ".join(f"`{s.get('method') or ''} {s['path']}`" for s in n["serves"]))
    pending = [r for r in view["relations"] if r["state"] == "needs_review"]
    if pending:
        L += ["", f"Note: {len(pending)} call(s) are still marked *needs review*; treat them as less certain."]
    return "\n".join(L) + "\n"


README = """# Service interdependency export

Start with **llm-context.md**: it is one self-contained file meant to be given to an LLM (or read by a person).

| Question | File |
|---|---|
| Which services exist, where do they listen, what do they own? | llm-context.md (Services), services.json |
| Who calls whom, with which method/path, and how sure is it? | llm-context.md (Relations), graph.reviewed.json |
| What exactly is sent and returned on each call? | llm-context.md (payload samples), payloads/<repo>/payloads.json |
| How does a business flow cross services? | llm-context.md (Multi-service flows) |
| Why was a call matched to a service? | graph.reviewed.json (calls), verification.json, service-map.md |
| What does a repo do internally? | wikis/<repo>/ (the OpenWiki wiki) |

graph.reviewed.json, llm-context.md include the human review decisions. services.json, payloads/, service-map.md
and verification.json are the raw outputs of the automated run (before review).
"""


def build_zip(view: dict, ws: Path, project: str, trace_id: int) -> bytes:
    buf = io.BytesIO()
    root = f"trace-{trace_id}"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{root}/llm-context.md", llm_context(view, project, trace_id))
        z.writestr(f"{root}/README.md", README)
        z.writestr(f"{root}/graph.reviewed.json", json.dumps(reviewed_graph(view), indent=1, ensure_ascii=False))
        for src, dst in (("service-inventory/services.json", "services.json"), ("service-map/service-map.md", "service-map.md"),
                         ("service-map/verification.json", "verification.json")):
            if (ws / src).is_file(): z.write(ws / src, f"{root}/{dst}")
        for f in sorted((ws / "payloads").glob("*/payloads.json")):
            z.write(f, f"{root}/payloads/{f.parent.name}/payloads.json")
        for repo in view.get("repos") or []:
            kg = ws / repo / "kg" / "overlay.json"   # Graphify traces: routes, calls, queues and hostnames per repo
            if kg.is_file(): z.write(kg, f"{root}/knowledge-graph/{repo}.json")
            wiki = ws / repo / "openwiki"
            if not wiki.is_dir(): continue
            for f in sorted(wiki.rglob("*.md")):
                rel = f.relative_to(wiki)
                if any(part.startswith(".") for part in rel.parts) or OPEN_Q_FILE.match(f.name): continue
                z.writestr(f"{root}/wikis/{repo}/{rel.as_posix()}", strip_open_questions(f.read_text(errors="replace")))
    return buf.getvalue()
