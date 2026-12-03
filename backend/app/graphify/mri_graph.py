"""Knowledge-graph tools for the Graphify mode of MultiRepo Interdependency.

The LLM never opens source files directly. It sees each repo only through these functions:

  graph reading (gw):  seeds, node, code, file, find
  graph writing (kg):  service, route, call, queue, infra, seed_done, show

Layout of a workspace (MRI_WS):
  <repo>/graphify-out/graph.json   Graphify code-only graph (tree-sitter, no LLM)
  <repo>/kg/overlay.json           what the LLM steps add: services, routes, outbound calls, queues
  seeds/<repo>.json                step 1 output (deterministic)
Source code lives in MRI_SRC/<repo>, outside the workspace the agent can browse.

The same functions back two front ends: the `gw` / `kg` command lines (tools/gw, tools/kg) and
LangChain tools for Deep Agents (tools/deepagents_tools.py).
"""
import collections
import contextlib
import json
import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

WS = Path(os.environ.get("MRI_WS", "."))
SRC = Path(os.environ.get("MRI_SRC", "src"))
_LOCK = threading.RLock()


@contextlib.contextmanager
def using(ws, src):
    """Point the module at one workspace + source root for the duration of a call (thread-safe)."""
    global WS, SRC
    with _LOCK:
        old = (WS, SRC)
        WS, SRC = Path(ws), Path(src)
        try:
            yield
        finally:
            WS, SRC = old

NET_IMPORT = re.compile(r"express|gorilla_mux|net_http$|go_kit_kit_transport_http|^request$|axios|node-fetch|superagent|got$|"
                        r"resttemplate|webclient|feign|amqp|rabbit|kafka|nats|grpc|requests$|httpx|aiohttp|flask|fastapi|"
                        r"django|spring.*web|okhttp|retrofit|HttpClient", re.I)
ROUTE_ANN = re.compile(r"(Request|Get|Post|Put|Delete|Patch)Mapping$|RabbitListener$|RabbitHandler$|KafkaListener$|"
                       r"JmsListener$|^route$|^(app|router)\.(get|post|put|delete|patch)$|Path$|GET$|POST$", re.I)
NET_RECV = re.compile(r"RestTemplate|AsyncRestTemplate|WebClient|RabbitTemplate|AmqpTemplate|KafkaTemplate|JmsTemplate|"
                      r"http\.Client|HttpClient|OkHttpClient|Feign", re.I)
TEST = re.compile(r"(^|/)(test|tests|e2e|spec|__tests__|src/test|testdata)/|_test\.go$|\.spec\.|\.test\.|(^|/)Test\w*\.java$|Tests?\.java$")
NON_CODE = re.compile(r"\.(ya?ml|json|md|sh|xml|properties|sql|html|css|txt|lock)$|Dockerfile|Makefile|(^|/)\.", re.I)
DEPLOY_FILE = re.compile(r"(^|/)(docker-compose[^/]*\.ya?ml|compose\.ya?ml|[^/]*k8s[^/]*\.ya?ml|[^/]*deployment[^/]*\.ya?ml|"
                         r"[^/]*-svc\.ya?ml|[^/]*-dep\.ya?ml|Dockerfile[^/]*|application[^/]*\.(properties|ya?ml)|\.env[^/]*)$", re.I)
SKIP_DIRS = {".git", "node_modules", "vendor", "graphify-out", "kg", "openwiki", "public", "dist", "build", "target"}

_cache = {}


# ------------------------------------------------------------------ loading
def repos():
    return sorted(p.parent.parent.name for p in WS.glob("*/graphify-out/graph.json"))


def _repo(repo):
    if repo:
        if repo not in repos():
            raise ValueError(f"unknown repo {repo!r}; repos: {', '.join(repos())}")
        return repo
    r = os.environ.get("GW_REPO") or (repos()[0] if len(repos()) == 1 else None)
    if not r:
        raise ValueError(f"say which repo (-r): {', '.join(repos())}")
    return r


def G(repo):
    p = WS / repo / "graphify-out" / "graph.json"
    key = (str(p), p.stat().st_mtime)
    if key in _cache:
        return _cache[key]
    g = json.load(open(p))
    N = {n["id"]: n for n in g["nodes"]}
    OUT, IN = collections.defaultdict(list), collections.defaultdict(list)
    for e in g.get("edges") or g.get("links") or []:
        OUT[e["source"]].append(e)
        IN[e["target"]].append(e)
    _cache[key] = (N, OUT, IN)
    return _cache[key]


def short(i):
    return i if len(i) < 70 else i[:30] + "~" + i[-36:]


def resolve(repo, i):
    N, _, _ = G(repo)
    if i in N:
        return i
    if "~" in i:
        a, b = i.split("~", 1)
        c = [k for k in N if k.startswith(a) and k.endswith(b)]
    else:
        c = [k for k in N if k.endswith(i)] or [k for k in N if N[k]["label"].strip(".()") == i.strip(".()")]
    if len(c) == 1:
        return c[0]
    raise ValueError(f"{'ambiguous' if c else 'unknown'} id {i!r}" + (f": {[short(x) for x in c[:10]]}" if c else "; try find"))


def lab(repo, i):
    N, _, _ = G(repo)
    return N[i]["label"].replace("\n", " ") if i in N else i


def loc(n):
    return f'{n["source_file"]}:{n.get("source_location", "L1")}'


def line_of(n):
    return int(re.sub(r"\D", "", n.get("source_location", "L1")) or 1)


# ------------------------------------------------------------------ step 1: seeds (deterministic)
def _deployment(repo):
    """Hostnames and ports from compose files, k8s Services and Dockerfiles in this repo."""
    import yaml
    root = SRC / repo
    out = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if not p.is_file() or any(s in SKIP_DIRS for s in rel.split("/")[:-1]) or not DEPLOY_FILE.search(rel):
            continue
        text = p.read_text(errors="replace")
        if p.name.startswith("Dockerfile"):
            for m in re.finditer(r"^\s*EXPOSE\s+(\d+)", text, re.M):
                out.append({"file": rel, "line": text[:m.start()].count("\n") + 1, "kind": "dockerfile-expose", "port": int(m.group(1))})
            continue
        if not p.suffix in (".yml", ".yaml"):
            continue
        try:
            docs = list(yaml.safe_load_all(text))
        except Exception:
            continue
        for d in docs:
            if not isinstance(d, dict):
                continue
            if isinstance(d.get("services"), dict) or (rel.split("/")[-1].startswith("docker-compose") and isinstance(d, dict)):
                svcs = d.get("services") if isinstance(d.get("services"), dict) else d
                for name, s in (svcs or {}).items():
                    if not isinstance(s, dict) or not ("image" in s or "build" in s):
                        continue
                    m = re.search(rf"^\s*{re.escape(str(name))}\s*:", text, re.M)
                    image = str(s.get("image") or "")
                    self_ = image.split(":")[0].split("/")[-1] == repo or (bool(s.get("build")) and not image)
                    out.append({"file": rel, "line": text[:m.start()].count("\n") + 1 if m else 1, "kind": "compose-service",
                                "service": str(name), "hostname": str(s.get("hostname") or name), "image": image,
                                "ports": [str(x) for x in s.get("ports") or []], "self": self_})
            elif d.get("kind") == "Service":
                md = d.get("metadata") or {}
                out.append({"file": rel, "line": 1, "kind": "k8s-service", "hostname": md.get("name"),
                            "namespace": md.get("namespace"), "ports": [x.get("port") for x in (d.get("spec") or {}).get("ports") or []],
                            "self": repo in str(md.get("name")) or repo in json.dumps((d.get("spec") or {}).get("selector") or {})})
    return out


def compute_seeds(repo):
    N, OUT, _ = G(repo)
    by = collections.defaultdict(list)
    for n in N.values():
        if n.get("file_type") == "code" and n.get("_origin") == "ast":
            by[n["source_file"]].append(n)
    rows = []
    for f, ns in sorted(by.items()):
        if TEST.search(f) or NON_CODE.search(f):
            continue
        fids = {n["id"] for n in ns}
        imps = sorted({lab(repo, e["target"]) for i in fids for e in OUT[i]
                       if e["relation"] in ("imports", "imports_from") and NET_IMPORT.search(lab(repo, e["target"]))})
        callables = [n for n in ns if n.get("_callable") and not n.get("_callable_class")]
        hits = []
        for n in callables:
            why = []
            anns = {lab(repo, e["target"]) for e in OUT[n["id"]] if e.get("context") in ("attribute", "decorator")}
            r = sorted(a for a in anns if ROUTE_ANN.search(a.split(".")[-1]))
            if r:
                why.append("route-annotation:" + ",".join(r))
            recv = {c.get("receiver_type") for c in (n.get("metadata") or {}).get("unresolved_calls", [])}
            nr = sorted(x for x in recv if x and NET_RECV.search(x))
            if nr:
                why.append("network-client-call:" + ",".join(nr))
            if why:
                hits.append((n, why))
        for n, why in hits:
            rows.append({"id": n["id"], "label": n["label"], "file": f, "line": line_of(n), "why": "; ".join(why)})
        if not hits and imps:
            fnode = next((n for n in ns if n["label"] == os.path.basename(f) or n.get("source_location") in (None, "L1")), ns[0])
            rows.append({"id": fnode["id"], "label": os.path.basename(f), "file": f, "line": 1,
                         "why": "imports " + ",".join(imps),
                         "callables": [n["label"] for n in callables][:15],
                         "whole_file": not callables})
    return {"repo": repo, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "seeds": rows, "deployment": _deployment(repo)}


def seeds(repo=None):
    repo = _repo(repo)
    p = WS / "seeds" / f"{repo}.json"
    d = json.load(open(p)) if p.exists() else compute_seeds(repo)
    done = {x["seed"]: x for x in overlay(repo).get("seed_verdicts", [])}
    lines = [f"repo {repo}: {len(d['seeds'])} seeds"]
    for s in d["seeds"]:
        v = done.get(s["id"])
        extra = (" | callables: " + ", ".join(s["callables"])) if s.get("callables") else (" | no symbols: read whole file" if s.get("whole_file") else "")
        lines.append(f"- {short(s['id'])} | {s['label']} | {s['file']}:L{s['line']} | {s['why']}{extra}" + (f"  [done: {v['verdict']}]" if v else ""))
    if d["deployment"]:
        lines.append("deployment facts (compose / k8s / Dockerfile):")
        for x in d["deployment"]:
            lines.append("- " + json.dumps(x))
    return "\n".join(lines)


# ------------------------------------------------------------------ graph reading
def node(i, repo=None):
    repo = _repo(repo)
    N, OUT, IN = G(repo)
    i = resolve(repo, i)
    n = N[i]
    lines = [f"{short(i)} | {lab(repo, i)} | {loc(n)} | meta={json.dumps(n.get('metadata', {}))[:600]}"]
    groups = collections.defaultdict(list)
    for e in OUT[i]:
        if e["relation"] in ("imports", "imports_from") and e.get("context") == "import":
            groups["imports"].append(lab(repo, e["target"]))
        else:
            groups[e["relation"] + (("/" + e["context"]) if e.get("context") else "")].append(
                f'{short(e["target"])} ({lab(repo, e["target"])}) [{e["confidence"]}]')
    for k, v in groups.items():
        lines.append(f"  out {k}: " + "; ".join(v[:25]) + (" ..." if len(v) > 25 else ""))
    callers = [f'{short(e["source"])} ({lab(repo, e["source"])})' for e in IN[i] if e["relation"] in ("calls", "references")]
    if callers:
        lines.append("  in callers/refs: " + "; ".join(callers[:20]))
    return "\n".join(lines)


def _numbered(lines, start, cap):
    seg = lines[start:start + cap]
    out = [f"{start + k + 1:4d} {l}" for k, l in enumerate(seg)]
    if start + cap < len(lines):
        out.append(f"... ({len(lines) - start - cap} more lines; continue with --from {start + cap + 1})")
    return "\n".join(out)


def code(i, repo=None, from_line=None, cap=120):
    repo = _repo(repo)
    N, _, _ = G(repo)
    i = resolve(repo, i)
    n = N[i]
    lines = (SRC / repo / n["source_file"]).read_text(errors="replace").splitlines()
    start = line_of(n) - 1
    whole = n["label"] == os.path.basename(n["source_file"]) or start == 0
    if from_line:
        return _numbered(lines, max(0, int(from_line) - 1), cap * 2)
    if whole:
        return _numbered(lines, 0, cap * 2)
    while start > 0 and re.match(r"\s*(@|//|#|\*|/\*)", lines[start - 1]):
        start -= 1
    depth, seen, end = 0, False, start
    for k in range(start, min(len(lines), start + cap)):
        depth += lines[k].count("{") - lines[k].count("}")
        seen = seen or "{" in lines[k]
        end = k
        if seen and depth <= 0:
            break
    return _numbered(lines, start, end - start + 1)


def file(path, repo=None, from_line=None):
    """Read a non-code file (config, compose, Dockerfile, properties) of the repo."""
    repo = _repo(repo)
    p = (SRC / repo / path).resolve()
    if (SRC / repo).resolve() not in p.parents or not p.is_file():
        raise ValueError(f"no file {path!r} in {repo}")
    return _numbered(p.read_text(errors="replace").splitlines(), max(0, int(from_line or 1) - 1), 240)


def find(text, repo=None):
    repo = _repo(repo)
    N, _, _ = G(repo)
    t = text.lower()
    m = [n for n in N.values() if t in n["label"].lower() or t in n["id"].lower() or t in n["source_file"].lower()]
    out = [f"- {short(n['id'])} | {n['label']} | {loc(n)}" for n in m[:30]]
    if len(m) > 30:
        out.append(f"... {len(m)} matches")
    return "\n".join(out) or "no matches"


# ------------------------------------------------------------------ graph writing (overlay)
def _opath(repo):
    return WS / repo / "kg" / "overlay.json"


def overlay(repo):
    p = _opath(repo)
    if p.exists():
        return json.load(open(p))
    return {"repo": repo, "nodes": [], "edges": [], "seed_verdicts": []}


def _save(repo, o):
    p = _opath(repo)
    p.parent.mkdir(parents=True, exist_ok=True)
    o["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(o, indent=1))
    tmp.replace(p)


def _ev(repo, evidence):
    """'file:line' or 'file:Lx-Ly' -> {file, lines}; checks the file exists."""
    out = []
    for e in (evidence if isinstance(evidence, list) else [evidence]):
        if not e:
            continue
        m = re.match(r"(.+?):L?(\d+)(?:-L?(\d+))?$", str(e).strip())
        if not m:
            raise ValueError(f"evidence {e!r} must look like path/to/File.java:12 or path:12-18")
        f = m.group(1)
        if not (SRC / repo / f).is_file():
            raise ValueError(f"evidence file {f!r} does not exist in {repo}")
        out.append({"file": f, "lines": f"L{m.group(2)}" + (f"-L{m.group(3)}" if m.group(3) else "")})
    if not out:
        raise ValueError("evidence is required (file:line)")
    return out


def _upsert(repo, nodeobj, edges=()):
    o = overlay(repo)
    o["nodes"] = [n for n in o["nodes"] if n["id"] != nodeobj["id"]] + [nodeobj]
    keys = {(e["source"], e["target"], e["relation"]) for e in edges}
    o["edges"] = [e for e in o["edges"] if (e["source"], e["target"], e["relation"]) not in keys] + list(edges)
    _save(repo, o)
    return f"saved {nodeobj['type']} {nodeobj['id']}"


def _handler(repo, handler):
    if not handler:
        return None
    if handler in ("startup", "config", "scheduler"):
        return handler
    return resolve(repo, handler)


def kg_service(repo=None, name=None, kind="http-api", language=None, framework=None, hostnames=(), ports=(), evidence=None, notes=None):
    repo = _repo(repo)
    name = name or repo
    ports_ = []
    for p in ports or []:
        num, _, role = str(p).partition(":")
        ports_.append({"port": int(num), "role": role or "listen"})
    n = {"id": f"service:{repo}/{name}", "type": "service", "repo": repo, "name": name, "kind": kind,
         "language": language, "framework": framework, "hostnames": sorted(set(hostnames or [])), "ports": ports_,
         "evidence": _ev(repo, evidence), "notes": [notes] if notes else [], "_origin": "llm-walk"}
    return _upsert(repo, n)


def kg_route(repo=None, method=None, path=None, handler=None, evidence=None, protocol="http", summary=None, service=None):
    repo = _repo(repo)
    method = (method or "").upper()
    h = _handler(repo, handler)
    n = {"id": f"route:{repo}:{method} {path}", "type": "route", "repo": repo, "service": service or repo, "protocol": protocol,
         "method": method, "path": path, "handler": h, "summary": summary, "evidence": _ev(repo, evidence), "_origin": "llm-walk"}
    edges = [{"source": h, "target": n["id"], "relation": "serves", "confidence": "INFERRED", "_origin": "llm-walk"}] if h else []
    return _upsert(repo, n, edges)


def kg_call(repo=None, method=None, host=None, path=None, url_source="literal", target=None, handler=None, chain=(),
            evidence=None, protocol="http", body_urls=None, purpose=None, request_field=None, service=None):
    repo = _repo(repo)
    method = (method or "").upper()
    if url_source not in ("literal", "config", "env", "runtime", "unknown"):
        raise ValueError("url_source must be literal, config, env, runtime or unknown")
    if url_source == "runtime" and not request_field:
        raise ValueError("a runtime URL needs request_field: the request/response field the URL comes from")
    h = _handler(repo, handler)
    tgt = target or (f"http://{host}{path or ''}" if host else (f"runtime:{request_field}" if request_field else "unknown"))
    n = {"id": f"call:{repo}:{method} {tgt}", "type": "call", "repo": repo, "service": service or repo, "protocol": protocol,
         "method": method, "calls_host": host, "path": path, "target": tgt, "url_source": url_source,
         "request_field": request_field, "handler": h, "chain": list(chain or []), "body_urls": body_urls or {},
         "purpose": purpose, "evidence": _ev(repo, evidence), "_origin": "llm-walk"}
    edges = [{"source": h, "target": n["id"], "relation": "calls_out", "confidence": "INFERRED", "_origin": "llm-walk"}] if h else []
    return _upsert(repo, n, edges)


def kg_queue(repo=None, direction=None, destination=None, broker="rabbitmq", routing_key=None, exchange=None,
             message_type=None, handler=None, evidence=None, service=None):
    repo = _repo(repo)
    if direction not in ("publishes", "consumes"):
        raise ValueError("direction must be publishes or consumes")
    h = _handler(repo, handler)
    n = {"id": f"queue:{repo}:{direction} {destination}", "type": "queue", "repo": repo, "service": service or repo,
         "direction": direction, "broker": broker, "destination": destination, "exchange": exchange,
         "routing_key": routing_key, "message_type": message_type, "handler": h, "evidence": _ev(repo, evidence),
         "_origin": "llm-walk"}
    edges = [{"source": h, "target": n["id"], "relation": direction, "confidence": "INFERRED", "_origin": "llm-walk"}] if h else []
    return _upsert(repo, n, edges)


def kg_infra(repo=None, kind=None, name=None, technology=None, evidence=None, service=None):
    repo = _repo(repo)
    n = {"id": f"infra:{repo}:{name}", "type": "infra", "repo": repo, "service": service or repo, "kind": kind,
         "name": name, "technology": technology, "evidence": _ev(repo, evidence), "_origin": "llm-walk"}
    return _upsert(repo, n)


def kg_seed_done(seed, verdict, note=None, repo=None):
    repo = _repo(repo)
    if verdict not in ("network", "none", "test-or-ops", "covered-elsewhere"):
        raise ValueError("verdict must be network, none, test-or-ops or covered-elsewhere")
    sid = resolve(repo, seed)
    o = overlay(repo)
    o["seed_verdicts"] = [v for v in o["seed_verdicts"] if v["seed"] != sid] + [{"seed": sid, "verdict": verdict, "note": note}]
    _save(repo, o)
    return f"seed {short(sid)}: {verdict}"


def kg_show(repo=None):
    repo = _repo(repo)
    o = overlay(repo)
    out = [f"{repo}: {len(o['nodes'])} nodes, {len(o['edges'])} edges, {len(o['seed_verdicts'])} seed verdicts"]
    for n in o["nodes"]:
        brief = {k: n.get(k) for k in ("method", "path", "target", "direction", "destination", "hostnames", "url_source") if n.get(k)}
        out.append(f"- {n['type']}: {n['id']} {json.dumps(brief)}")
    return "\n".join(out)
