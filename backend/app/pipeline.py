"""The "Trace project" pipeline.

real mode:
  1. fetch      clone GitHub repos / use uploaded sources
  2. openwiki   generate an OpenWiki wiki in every repo, in parallel, with OpenWiki's own
                engine (LangChain Deep Agents) and the configured model / API key
  3. workspace  copy the wikis + the 4 skills into a trace workspace
  4. skill 1    openwiki-service-inventory   -> service-inventory/services.json
  5. skill 2    openwiki-payload-samples (one isolated run per repo, in parallel) -> payloads/
  6. skill 3    openwiki-service-map         -> service-map/graph.json
  7. skill 4    openwiki-map-verify          -> service-map/verification.json, graph.verified.json
  8. load       store every result in Postgres

Skills 1-4 each run as one LangChain Deep Agents run (see agent.py).

demo mode copies the stored results for the 8 demo repos and loads them, with no model calls.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from . import agent
from .config import (DATA_DIR, DEMO_DIR, GIT_BIN, OPENWIKI_BIN, OPENWIKI_ENV, PARALLEL_REPOS, SKILLS_DIR,
                     STEP_TIMEOUT_SEC)
from .db import SessionLocal
from .models import Repo, Trace, TraceResult

SKILLS = ["openwiki-service-inventory", "openwiki-payload-samples", "openwiki-service-map", "openwiki-map-verify"]

_lock = threading.Lock()


# ---------------------------------------------------------------- paths
def project_dir(pid: int) -> Path: return DATA_DIR / "projects" / str(pid)
def repo_src(pid: int, name: str) -> Path: return project_dir(pid) / "repos" / name
def trace_dir(tid: int) -> Path: return DATA_DIR / "traces" / str(tid)
def workspace(tid: int) -> Path: return trace_dir(tid) / "ws"


# ---------------------------------------------------------------- trace state helpers
def _update(tid, **kw):
    with _lock, SessionLocal() as db:
        t = db.get(Trace, tid)
        for k, v in kw.items(): setattr(t, k, v)
        db.commit()


def log(tid, msg):
    stamp = datetime.now().strftime("%H:%M:%S")
    with _lock, SessionLocal() as db:
        t = db.get(Trace, tid)
        t.log = (t.log or "") + f"[{stamp}] {msg}\n"
        db.commit()


def _set_repo(pid, name, **kw):
    with _lock, SessionLocal() as db:
        r = db.query(Repo).filter_by(project_id=pid, name=name).one_or_none()
        if r:
            for k, v in kw.items(): setattr(r, k, v)
            db.commit()


def _run(cmd, cwd, logfile: Path, timeout=STEP_TIMEOUT_SEC, env=None):
    logfile.parent.mkdir(parents=True, exist_ok=True)
    cmd = [shutil.which(cmd[0]) or cmd[0]] + list(cmd[1:])   # finds openwiki.cmd on Windows
    with open(logfile, "ab") as out:
        out.write(f"\n$ {' '.join(cmd)}\n".encode())
        out.flush()
        p = subprocess.run(cmd, cwd=str(cwd), stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                           timeout=timeout, env={**os.environ, **(env or {})}, shell=False)
    return p.returncode


def _tail(logfile: Path, n=6):
    try:
        lines = [l for l in logfile.read_text(errors="replace").splitlines() if l.strip()]
        return "\n".join("    " + l[:300] for l in lines[-n:])
    except Exception:
        return ""


UsageLimit = agent.ModelError

OPENWIKI_REFUSED = re.compile(r"(authentication_error|invalid x-api-key|rejected the credentials|credit balance|rate.?limit|429|quota)[^\n]*", re.I)


_LLM: dict[int, dict] = {}   # trace id -> model settings for that run (from llm_settings.resolve); never put in os.environ


def skill(prompt, cwd, logfile, step, tid, graph=None):
    agent.run_skill(prompt, cwd, logfile, step=step, trace_id=tid, llm=_LLM.get(tid), graph=graph)


def _resolve_llm(tid, pid):
    from . import llm_settings
    from .models import Project, User
    with SessionLocal() as db:
        p = db.get(Project, pid)
        u = db.get(User, p.owner_id) if p else None
        llm = llm_settings.resolve(u)
    _LLM[tid] = llm
    who = {"yours": "your API key", "server": "the server's API key", "none": "no API key"}[llm["key_source"]]
    log(tid, f"model: {llm['provider']}:{llm['model']} with {who}")
    if llm["key_source"] == "none":
        raise UsageLimit("No API key: add your Anthropic API key under Settings, then run the trace again.")


# ---------------------------------------------------------------- steps
BUNDLED_MARK = ".mri-bundled"   # repo folder filled from code shipped with the app (the Sock Shop demo): never cloned/pulled


def fetch(tid, pid, repos):
    for r in repos:
        src = repo_src(pid, r["name"])
        if (src / BUNDLED_MARK).exists():
            log(tid, f"{r['name']}: using the bundled copy of {r['source']}")
        elif r["source_type"] == "github":
            if (src / ".git").exists():
                log(tid, f"{r['name']}: already cloned, pulling latest")
                _run([GIT_BIN, "-C", str(src), "pull", "--ff-only"], src, trace_dir(tid) / "logs" / f"fetch-{r['name']}.log", 600)
            else:
                log(tid, f"{r['name']}: cloning {r['source']}")
                src.parent.mkdir(parents=True, exist_ok=True)
                rc = _run([GIT_BIN, "clone", "--depth", "1", r["source"], str(src)], src.parent,
                          trace_dir(tid) / "logs" / f"fetch-{r['name']}.log", 900)
                if rc != 0: raise RuntimeError(f"git clone failed for {r['source']}")
        elif r["source_type"] == "demo":
            if not (src / "openwiki" / "index.md").exists():
                raise RuntimeError(f"{r['name']}: the stored demo wiki is missing; run a 'Demo data' trace or delete this project")
            log(tid, f"{r['name']}: built-in demo repo (stored wiki, no source code)")
        elif not src.exists():
            raise RuntimeError(f"{r['name']}: uploaded source is missing; upload it again")
        _set_repo(pid, r["name"], status="fetched", error=None)


def _ensure_git(src: Path, logfile: Path):
    """OpenWiki needs a Git work tree with a commit."""
    if not (src / ".git").exists():
        _run([GIT_BIN, "init", "-q"], src, logfile, 120)
    env = {"GIT_AUTHOR_NAME": "mri", "GIT_AUTHOR_EMAIL": "mri@localhost", "GIT_COMMITTER_NAME": "mri", "GIT_COMMITTER_EMAIL": "mri@localhost"}
    if _run([GIT_BIN, "rev-parse", "HEAD"], src, logfile, 60) != 0:
        _run([GIT_BIN, "add", "-A"], src, logfile, 600, env)
        _run([GIT_BIN, "commit", "-q", "-m", "snapshot for OpenWiki"], src, logfile, 600, env)


def openwiki_one(tid, pid, name, reuse, demo=False):
    src = repo_src(pid, name)
    lf = trace_dir(tid) / "logs" / f"openwiki-{name}.log"
    if reuse and (src / "openwiki" / "index.md").exists():
        log(tid, f"{name}: existing OpenWiki wiki found, reusing it")
        _set_repo(pid, name, status="wiki ready")
        return
    if demo:   # built-in demo repos ship only their wiki, so there is no source code to regenerate it from
        _set_repo(pid, name, error="Built-in demo repo: no source code, so its wiki cannot be regenerated. "
                                   "Tick 'Reuse existing wikis' to trace it.")
        raise RuntimeError(f"{name}: built-in demo repo has no source code; tick 'Reuse existing wikis' to use its stored wiki")
    _set_repo(pid, name, status="generating wiki")
    log(tid, f"{name}: generating OpenWiki wiki")
    _ensure_git(src, lf)
    # OpenWiki's own engine (built on LangChain Deep Agents), headless, with our model and API key
    start = lf.stat().st_size if lf.exists() else 0
    env = {**OPENWIKI_ENV(_LLM.get(tid)), "OPENWIKI_TRACE_THREAD_ID": f"mri-trace-{tid}-{name}"}
    rc = _run([OPENWIKI_BIN, "--init", "-p"], src, lf, env=env)
    out = lf.read_bytes()[start:].decode(errors="replace")
    m = OPENWIKI_REFUSED.search(out[-4000:]) if rc != 0 else None
    if m:
        raise UsageLimit(f"OpenWiki could not run on {name}: the model provider refused it ({m.group(0).strip()[:200]}). "
                         "Check the API key (Settings, or .env), credit and rate limits, then run the trace again.")
    if not (src / "openwiki" / "index.md").exists():
        _set_repo(pid, name, status="wiki failed", error=f"OpenWiki did not produce a wiki (exit {rc}); see {lf}")
        raise RuntimeError(f"{name}: OpenWiki failed (exit {rc})\n{_tail(lf)}")
    _set_repo(pid, name, status="wiki ready")
    log(tid, f"{name}: wiki ready")


def build_workspace(tid, pid, names):
    ws = workspace(tid)
    if ws.exists(): shutil.rmtree(ws)
    for n in names:
        shutil.copytree(repo_src(pid, n) / "openwiki", ws / n / "openwiki")
    copy_skills(ws)
    return ws


def copy_skills(dest: Path):
    for s in SKILLS:
        shutil.copytree(SKILLS_DIR / s, dest / "skills" / s,
                        ignore=shutil.ignore_patterns("test-run", "__pycache__"), dirs_exist_ok=True)


def skill_inventory(tid, ws):
    lf = trace_dir(tid) / "logs" / "skill1-inventory.log"
    skill("Use the openwiki-service-inventory skill (/skills/openwiki-service-inventory/SKILL.md) on this workspace. "
           "It holds the OpenWiki wikis of several repos, one folder per repo. No OpenWiki MCP server is available, "
           "so work from the wiki files. Write the outputs to ./service-inventory. No user is available for questions.", ws, lf, "skill1-inventory", tid)
    if not (ws / "service-inventory" / "services.json").exists():
        raise RuntimeError("Skill 1 did not write service-inventory/services.json\n" + _tail(lf))


def _payload_one(tid, ws, inv, name):
    d = trace_dir(tid) / "payload-runs" / name
    if d.exists(): shutil.rmtree(d)
    shutil.copytree(ws / name / "openwiki", d / "openwiki")
    copy_skills(d)
    sub = dict(inv)
    sub["repos"] = [name]
    sub["services"] = [s for s in inv.get("services", []) if s.get("repo") == name]
    sub["libraries"] = [x for x in inv.get("libraries", []) if x.get("repo") == name]
    sub["unclassified"] = [x for x in inv.get("unclassified", []) if x.get("repo") == name]
    sub["open_questions"] = [q for q in inv.get("open_questions", []) if q.startswith(name + ":")]
    (d / "service-inventory").mkdir(parents=True)
    (d / "service-inventory" / "services.json").write_text(json.dumps(sub, indent=1))
    if not sub["services"]:
        return name, "no services"
    lf = trace_dir(tid) / "logs" / f"skill2-payloads-{name}.log"
    skill("Use the openwiki-payload-samples skill (/skills/openwiki-payload-samples/SKILL.md) on this repository. "
           "Its OpenWiki wiki is in ./openwiki and the step 1 inventory is in ./service-inventory/services.json. "
           "There is no OpenWiki MCP server: work from the wiki files. Write the outputs to ./payloads. "
           "No user is available for questions.", d, lf, f"skill2-payloads-{name}", tid)
    out = d / "payloads" / "payloads.json"
    if not out.exists():
        return name, "failed"
    (ws / "payloads" / name).mkdir(parents=True, exist_ok=True)
    shutil.copy(out, ws / "payloads" / name / "payloads.json")
    if (d / "payloads" / "payloads.md").exists():
        shutil.copy(d / "payloads" / "payloads.md", ws / "payloads" / name / "payloads.md")
    return name, "ok"


def skill_payloads(tid, ws, names):
    inv = json.loads((ws / "service-inventory" / "services.json").read_text())
    with ThreadPoolExecutor(max_workers=max(1, PARALLEL_REPOS)) as ex:
        futs = [ex.submit(_payload_one, tid, ws, inv, n) for n in names]
        failed = []
        for f in as_completed(futs):
            n, st = f.result()
            log(tid, f"payload samples {n}: {st}")
            if st == "failed": failed.append(n)
    if failed:
        raise RuntimeError(f"Payload samples failed for {', '.join(sorted(failed))}; see logs/skill2-payloads-<repo>.log")


def skill_map(tid, ws):
    lf = trace_dir(tid) / "logs" / "skill3-map.log"
    skill("Use the openwiki-service-map skill (/skills/openwiki-service-map/SKILL.md) on this workspace. "
           "It holds the OpenWiki wikis of several repos (one folder per repo), the step 1 inventory in "
           "./service-inventory/services.json and the step 1.5 payload samples in ./payloads. No OpenWiki MCP server "
           "is available, so work from the wiki files. Write the outputs to ./service-map. No user is available for questions.", ws, lf, "skill3-map", tid)
    if not (ws / "service-map" / "graph.json").exists():
        raise RuntimeError("Skill 3 did not write service-map/graph.json\n" + _tail(lf))


def skill_verify(tid, ws):
    lf = trace_dir(tid) / "logs" / "skill4-verify.log"
    skill("Use the openwiki-map-verify skill (/skills/openwiki-map-verify/SKILL.md) on this workspace. "
           "It holds the OpenWiki wikis of several repos (one folder per repo), the inventory in "
           "./service-inventory/services.json, payload samples in ./payloads, and the service map in "
           "./service-map/graph.json. There is no OpenWiki MCP server: work from the wiki files. Write the "
           "outputs to ./service-map. No user is available for questions; put anything undecided in the human review list.", ws, lf, "skill4-verify", tid)
    if not (ws / "service-map" / "verification.json").exists():
        # fall back to the deterministic checker so the UI still gets scenarios
        log(tid, "skill 4 wrote no verification.json; running its checker script directly")
        _run([sys.executable, str(SKILLS_DIR / "openwiki-map-verify" / "scripts" / "verify.py"),
              "service-map/graph.json", "payloads", "-o", "service-map/verification.json"], ws, lf, 600)


def load_results(tid, ws):
    def rd(p):
        p = ws / p
        if not p.exists(): return None
        return json.loads(p.read_text()) if p.suffix == ".json" else {"text": p.read_text(errors="replace")}
    payload_items = []
    for f in sorted((ws / "payloads").glob("*/payloads.json")):
        try: payload_items += json.loads(f.read_text()).get("items", [])
        except Exception: pass
    res = {
        "services": rd("service-inventory/services.json"),
        "payloads": {"items": payload_items},
        "graph": rd("service-map/graph.verified.json") or rd("service-map/graph.json"),
        "graph_raw": rd("service-map/graph.json"),
        "verification": rd("service-map/verification.json"),
        "service_map_md": rd("service-map/service-map.md"),
        "verification_md": rd("service-map/verification.md"),
    }
    with _lock, SessionLocal() as db:
        db.query(TraceResult).filter_by(trace_id=tid).delete()
        for k, v in res.items():
            if v is not None: db.add(TraceResult(trace_id=tid, kind=k, data=v))
        db.commit()


# ---------------------------------------------------------------- orchestration
def run_trace(tid: int, pid: int, repos: list[dict], mode: str, reuse_wikis: bool):
    try:
        _update(tid, status="running")
        names = [r["name"] for r in repos]
        if mode in ("graphify", "graphify-demo"):
            from . import pipeline_graphify
            pipeline_graphify.run(tid, pid, repos, mode)
        elif mode == "demo":
            _update(tid, step="Loading demo results", progress=50)
            log(tid, "Demo mode: loading stored results for the 8 demo repos (no model calls)")
            ws = workspace(tid)
            if ws.exists(): shutil.rmtree(ws)
            shutil.copytree(DEMO_DIR / "ws", ws)
            _update(tid, repos=sorted(p.name for p in ws.iterdir() if (p / "openwiki").is_dir()))
        else:
            if not repos: raise RuntimeError("Add at least one repo before tracing")
            _resolve_llm(tid, pid)
            _update(tid, step="1/8 Fetching repos", progress=3)
            fetch(tid, pid, repos)

            _update(tid, step="2/8 OpenWiki per repo", progress=8)
            errs = []
            with ThreadPoolExecutor(max_workers=max(1, PARALLEL_REPOS)) as ex:
                demo = {r["name"] for r in repos if r["source_type"] == "demo"}
                futs = {ex.submit(openwiki_one, tid, pid, n, reuse_wikis, n in demo): n for n in names}
                for f in as_completed(futs):
                    try: f.result()
                    except UsageLimit: raise
                    except Exception as e: errs.append(str(e)); log(tid, str(e))
            ok = [n for n in names if (repo_src(pid, n) / "openwiki" / "index.md").exists()]
            if not ok: raise RuntimeError("No repo produced a wiki")
            if errs: log(tid, f"continuing with {len(ok)} of {len(names)} repos")

            _update(tid, step="3/8 Building workspace", progress=40)
            ws = build_workspace(tid, pid, ok)

            _update(tid, step="4/8 Find services & URLs", progress=45)
            log(tid, "interdependency service: listing services, hostnames, endpoints, calls and queues")
            skill_inventory(tid, ws)

            _update(tid, step="5/8 Sample payloads", progress=60)
            log(tid, "interdependency service: generating sample payloads, one isolated run per repo")
            skill_payloads(tid, ws, ok)

            _update(tid, step="6/8 Map services", progress=75)
            log(tid, "interdependency service: matching calls to services across repos")
            skill_map(tid, ws)

            _update(tid, step="7/8 Verify map", progress=88)
            log(tid, "interdependency service: checking the map against the payloads")
            skill_verify(tid, ws)
            _update(tid, repos=ok)

        _update(tid, step="Saving results", progress=96)
        load_results(tid, workspace(tid))
        log(tid, "done")
        _update(tid, status="done", step="Done", progress=100, finished_at=datetime.now(timezone.utc))
    except Exception as e:
        log(tid, f"FAILED: {e}")
        if not isinstance(e, UsageLimit):
            log(tid, traceback.format_exc(limit=3))
        _update(tid, status="failed", finished_at=datetime.now(timezone.utc))
    finally:
        _LLM.pop(tid, None)


def start_trace(tid, pid, repos, mode, reuse_wikis):
    th = threading.Thread(target=run_trace, args=(tid, pid, repos, mode, reuse_wikis), daemon=True)
    th.start()


SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def safe_name(s: str) -> str:
    s = SAFE.sub("-", s).strip("-.")
    return s[:100] or "repo"
