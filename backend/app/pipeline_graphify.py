"""The "Graphify, no wiki" trace: code graphs + a knowledge graph the LLM steps fill in.

  1. fetch       clone GitHub repos / use uploaded or bundled sources            (no LLM)
  2. graphs      graphify extract --code-only per repo -> ws/<repo>/graphify-out    (no LLM, tree-sitter)
  3. seeds       starting points + hostnames from compose/k8s -> ws/seeds/          (no LLM)
  4. walk        graphify-walk, one run per repo: routes, calls, queues, hostnames -> ws/<repo>/kg/overlay.json
  5. inventory   graphify-service-inventory: script -> service-inventory/services.json (LLM only for unwalked seeds)
  6. payloads    graphify-payload-samples, one run per repo -> payloads/<repo>/payloads.json
  7. map         graphify-service-map: scripts + LLM for leftovers -> service-map/graph.json
  8. verify      graphify-map-verify -> service-map/verification.json, graph.verified.json
  9. save        (pipeline.load_results; same result files as the OpenWiki path)

The agents see the trace workspace (no source code in it) plus the gw / kg tools; gw reads code from the
project's repos folder. graphify-demo mode loads the stored result in demo/graphify-ws (no model calls).
"""
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import pipeline as P
from .config import DEMO_DIR, PARALLEL_REPOS, SKILLS_DIR
from .graphify import mri_graph as M

GRAPHIFY_BIN = os.getenv("GRAPHIFY_BIN", "graphify")
SKILLS = ["graphify-seeds", "graphify-walk", "graphify-service-inventory", "graphify-payload-samples",
          "graphify-service-map", "graphify-map-verify"]
OUTPUT_DIRS = {"seeds", "skills", "service-inventory", "payloads", "service-map"}


def repos_in(ws):
    return sorted(p.name for p in ws.iterdir() if (p / "graphify-out" / "graph.json").exists())


def copy_skills(ws):
    for s in SKILLS:
        shutil.copytree(SKILLS_DIR / s, ws / "skills" / s, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)


def graph_one(tid, pid, ws, name):
    src, lf = P.repo_src(pid, name), P.trace_dir(tid) / "logs" / f"graphify-{name}.log"
    rc = P._run([GRAPHIFY_BIN, "extract", str(src), "--code-only", "--no-cluster", "--out", str(ws / name)], src, lf, 1800)
    g = ws / name / "graphify-out" / "graph.json"
    if not g.exists():
        raise RuntimeError(f"{name}: Graphify wrote no graph (exit {rc})\n{P._tail(lf)}")
    for junk in ("cache", "manifest.json", ".graphify_root", ".graphify_build.json"):
        p = ws / name / "graphify-out" / junk
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    shutil.rmtree(src / "graphify-out", ignore_errors=True)   # older Graphify versions also write next to the code
    P._run([GRAPHIFY_BIN, "export", "html", "--graph", "graphify-out/graph.json"], ws / name, lf, 600)
    n = json.loads(g.read_text())
    P.log(tid, f"{name}: code graph with {len(n.get('nodes', []))} nodes, {len(n.get('edges', n.get('links', [])))} edges")


def walk_one(tid, pid, ws, name):
    lf = P.trace_dir(tid) / "logs" / f"walk-{name}.log"
    P.skill(f"Use the graphify-walk skill (/skills/graphify-walk/SKILL.md) on the repo \"{name}\". The working folder holds "
            "the workspace: seeds/, one folder per repo with graphify-out/graph.json, and skills/. Use the gw and kg tools as "
            "the skill says (they default to this repo). No user is available for questions.",
            ws, lf, f"walk-{name}", tid, graph={"src": P.project_dir(pid) / "repos", "repo": name})
    with M.using(ws, P.project_dir(pid) / "repos"):
        o = M.overlay(name)
    kinds = {}
    for n in o["nodes"]: kinds[n["type"]] = kinds.get(n["type"], 0) + 1
    return name, kinds


def payloads_one(tid, pid, ws, name):
    lf = P.trace_dir(tid) / "logs" / f"payloads-{name}.log"
    P.skill(f"Use the graphify-payload-samples skill (/skills/graphify-payload-samples/SKILL.md) for the repo \"{name}\" only. "
            f"Its entries are the services with repo \"{name}\" in service-inventory/services.json. Read code only with the gw "
            f"tool (it defaults to this repo). Write payloads/{name}/payloads.json and payloads/{name}/payloads.md. "
            "No user is available for questions.", ws, lf, f"payloads-{name}", tid,
            graph={"src": P.project_dir(pid) / "repos", "repo": name})
    return name, (ws / "payloads" / name / "payloads.json").exists()


def _parallel(tid, fn, names, label):
    out, errs = {}, []
    with ThreadPoolExecutor(max_workers=max(1, PARALLEL_REPOS)) as ex:
        futs = {ex.submit(fn, n): n for n in names}
        for f in as_completed(futs):
            n = futs[f]
            try:
                out[n] = f.result()[1]
                P.log(tid, f"{label} {n}: {out[n]}")
            except P.UsageLimit:
                raise
            except Exception as e:
                errs.append(n); P.log(tid, f"{label} {n} failed: {e}")
    return out, errs


def _script(ws, skill, script, *args, lf):
    return P._run([sys.executable, "-I", str(ws / "skills" / skill / "scripts" / script), *args], ws, lf, 600)


def run(tid, pid, repos, mode):
    ws = P.workspace(tid)
    if mode == "graphify-demo":
        P._update(tid, step="Loading demo results", progress=50)
        P.log(tid, "Demo mode (Graphify): loading the stored result for the 8 Sock Shop repos (no model calls)")
        if ws.exists(): shutil.rmtree(ws)
        shutil.copytree(DEMO_DIR / "graphify-ws", ws)
        P._update(tid, repos=repos_in(ws))
        return

    if not repos: raise RuntimeError("Add at least one repo before tracing")
    names = [r["name"] for r in repos]
    P._resolve_llm(tid, pid)
    P._update(tid, step="1/9 Fetching repos", progress=3)
    P.fetch(tid, pid, repos)

    P._update(tid, step="2/9 Code graphs (Graphify)", progress=8)
    if ws.exists(): shutil.rmtree(ws)
    ws.mkdir(parents=True)
    _, errs = _parallel(tid, lambda n: (n, graph_one(tid, pid, ws, n)), names, "graph")
    ok = repos_in(ws)
    if not ok: raise RuntimeError("Graphify produced no graph for any repo")
    copy_skills(ws)

    P._update(tid, step="3/9 Seeds", progress=15)
    with M.using(ws, P.project_dir(pid) / "repos"):
        (ws / "seeds").mkdir(exist_ok=True)
        for n in ok:
            d = M.compute_seeds(n)
            (ws / "seeds" / f"{n}.json").write_text(json.dumps(d, indent=1))
            P.log(tid, f"{n}: {len(d['seeds'])} seeds, {len(d['deployment'])} deployment facts")

    P._update(tid, step="4/9 Walk the graphs", progress=20)
    P.log(tid, "walking each repo's graph from its seeds: routes, outbound calls, queues, hostnames")
    _parallel(tid, lambda n: walk_one(tid, pid, ws, n), ok, "walk")

    P._update(tid, step="5/9 Service inventory", progress=45)
    lf = P.trace_dir(tid) / "logs" / "inventory.log"
    _script(ws, "graphify-service-inventory", "kg_inventory.py", lf=lf)
    cov = json.loads((ws / "service-inventory" / "coverage.json").read_text())
    if any(c["missing"] for c in cov.values()):
        P.log(tid, "some seeds were not walked; running the inventory skill to cover them")
        P.skill("Use the graphify-service-inventory skill (/skills/graphify-service-inventory/SKILL.md) on this workspace. "
                "No user is available for questions.", ws, lf, "inventory", tid, graph={"src": P.project_dir(pid) / "repos"})
        _script(ws, "graphify-service-inventory", "kg_inventory.py", lf=lf)
    if not (ws / "service-inventory" / "services.json").exists():
        raise RuntimeError("The inventory script wrote no services.json\n" + P._tail(lf))
    P.log(tid, P._tail(lf, 1).strip())

    P._update(tid, step="6/9 Sample payloads", progress=55)
    inv = json.loads((ws / "service-inventory" / "services.json").read_text())
    with_services = sorted({s["repo"] for s in inv["services"]})
    _, errs = _parallel(tid, lambda n: payloads_one(tid, pid, ws, n), with_services, "payloads")
    if errs: raise RuntimeError(f"Payload samples failed for {', '.join(sorted(errs))}")

    P._update(tid, step="7/9 Map services", progress=75)
    lf = P.trace_dir(tid) / "logs" / "map.log"
    P.skill("Use the graphify-service-map skill (/skills/graphify-service-map/SKILL.md) on this workspace. It holds the repos "
            "(one folder each with graphify-out/graph.json and kg/overlay.json), seeds/, service-inventory/services.json and "
            "payloads/. Use gw -r <repo> and kg -r <repo> for code, run_skill_script for the skill's scripts. Write the outputs "
            "to service-map/. No user is available for questions.", ws, lf, "map", tid, graph={"src": P.project_dir(pid) / "repos"})
    if not (ws / "service-map" / "graph.json").exists():
        raise RuntimeError("The service map step wrote no service-map/graph.json\n" + P._tail(lf))

    P._update(tid, step="8/9 Verify map", progress=88)
    lf = P.trace_dir(tid) / "logs" / "verify.log"
    P.skill("Use the graphify-map-verify skill (/skills/graphify-map-verify/SKILL.md) on this workspace. Read code only with "
            "gw -r <repo>; run the skill's script with run_skill_script. Write the outputs to service-map/. No user is available "
            "for questions; put anything undecided in the human review list.", ws, lf, "verify", tid,
            graph={"src": P.project_dir(pid) / "repos"})
    if not (ws / "service-map" / "verification.json").exists():
        P.log(tid, "the verify step wrote no verification.json; running its checker script directly")
        _script(ws, "graphify-map-verify", "verify.py", "service-map/graph.json", "payloads", "-o", "service-map/verification.json", lf=lf)
    P._update(tid, repos=ok)
