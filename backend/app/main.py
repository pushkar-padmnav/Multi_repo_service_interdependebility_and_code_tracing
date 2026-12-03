import io
import json
import os
import re
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import export, llm_settings, pipeline, wiki
from .auth import COOKIE, check_password, current_user, hash_password, make_token
from .config import WORKER_MODE, TRACING_ON, LLM_MODEL, LLM_PROVIDER, ADMIN_PASSWORD, ADMIN_USER, ALLOW_SIGNUP, COOKIE_SECURE, DEMO_DIR, FRONTEND_DIST, SESSION_HOURS
from .db import SessionLocal, get_db, init_schema
from .models import Decision, Project, Repo, Trace, TraceResult, User
from .results import build_view

app = FastAPI(title="MultiRepoInterdependency")
DEFAULT_PROJECT = "My Project"


DEMO_PROJECT = "Sock Shop demo (8 repos)"
GRAPHIFY_DEMO_PROJECT = "Sock Shop demo, Graphify (8 repos)"


DEMO_GITHUB = "https://github.com/microservices-demo/{}.git"


def add_bundled_demo_repos(db: Session, pid: int) -> list[str]:
    """Add the 8 Sock Shop repos to a project: the stored OpenWiki wiki (demo/ws/<repo>), the GitHub link and the
    code bundled in demo/src/<repo> (marked as already fetched, so a re-trace needs no network)."""
    src_root, ws = DEMO_DIR / "src", DEMO_DIR / "ws"
    names = []
    for d in sorted(ws.iterdir()):
        if not (d / "openwiki" / "index.md").exists(): continue
        name, dest = d.name, pipeline.repo_src(pid, d.name)
        if dest.exists(): shutil.rmtree(dest)
        if (src_root / name).is_dir():
            shutil.copytree(src_root / name, dest)
            (dest / pipeline.BUNDLED_MARK).write_text(DEMO_GITHUB.format(name))
        shutil.copytree(d / "openwiki", dest / "openwiki")
        db.add(Repo(project_id=pid, name=name, source_type="github", source=DEMO_GITHUB.format(name), status="wiki ready"))
        names.append(name)
    return names


def seed_demo_project(db: Session, user: User):
    """Give a user the built-in Sock Shop demo once: the 8 repos (GitHub links, bundled code, stored wikis) and a
    finished trace loaded from demo/ws (no model calls). user.demo_seeded stops it coming back after a delete."""
    if user.demo_seeded or not (DEMO_DIR / "ws").exists(): return
    p = Project(owner_id=user.id, name=DEMO_PROJECT)
    db.add(p); db.flush()
    names = add_bundled_demo_repos(db, p.id)
    # "running" with a non-worker owner so neither the worker's queue nor its restart recovery touches it
    t = Trace(project_id=p.id, mode="demo", status="running", step="Seeding", repos=names,
              options={"reuse_wikis": True, "sources": [], "worker": "seed"})
    db.add(t)
    user.demo_seeded = True
    db.commit()
    pipeline.run_trace(t.id, p.id, [], "demo", True)   # copies demo/ws into the trace workspace and loads the results


def seed_graphify_demo_project(db: Session, user: User):
    """The same 8 repos traced the Graphify way (code graphs + knowledge graph, no wiki), loaded from
    demo/graphify-ws. user.graphify_demo_seeded stops it coming back after a delete."""
    gws = DEMO_DIR / "graphify-ws"
    if user.graphify_demo_seeded or not gws.exists(): return
    p = Project(owner_id=user.id, name=GRAPHIFY_DEMO_PROJECT)
    db.add(p); db.flush()
    names = []
    for d in sorted(gws.iterdir()):
        if not (d / "graphify-out" / "graph.json").exists(): continue
        name, dest, src = d.name, pipeline.repo_src(p.id, d.name), DEMO_DIR / "src" / d.name
        if dest.exists(): shutil.rmtree(dest)
        if src.is_dir():
            shutil.copytree(src, dest)
            (dest / pipeline.BUNDLED_MARK).write_text(DEMO_GITHUB.format(name))
        db.add(Repo(project_id=p.id, name=name, source_type="github", source=DEMO_GITHUB.format(name), status="graph ready"))
        names.append(name)
    t = Trace(project_id=p.id, mode="graphify-demo", status="running", step="Seeding", repos=names,
              options={"engine": "graphify", "sources": [], "worker": "seed"})
    db.add(t)
    user.graphify_demo_seeded = True
    db.commit()
    pipeline.run_trace(t.id, p.id, [], "graphify-demo", True)


@app.on_event("startup")
def startup():
    init_schema()
    with SessionLocal() as db:
        # in embedded mode, traces cut off by a restart are marked failed; the external worker does this itself
        if WORKER_MODE == "embedded" and os.getenv("RECOVER_TRACES", "true") != "false":
            for t in db.scalars(select(Trace).where(Trace.status.in_(["queued", "running"]))):
                t.status, t.log = "failed", (t.log or "") + "Interrupted: the server restarted during this trace.\n"
        if ADMIN_USER and ADMIN_PASSWORD and not db.scalar(select(User).where(User.username == ADMIN_USER)):
            u = User(username=ADMIN_USER, password_hash=hash_password(ADMIN_PASSWORD))
            db.add(u); db.flush()
            db.add(Project(owner_id=u.id, name=DEFAULT_PROJECT))
        db.commit()
        for u in db.scalars(select(User).where(User.demo_seeded.is_(False))).all():   # also backfills existing accounts
            seed_demo_project(db, u)
        for u in db.scalars(select(User).where(User.graphify_demo_seeded.is_(False))).all():
            seed_graphify_demo_project(db, u)


# ------------------------------------------------------------------ auth
class Creds(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=200)


def _login_response(resp: Response, user: User):
    resp.set_cookie(COOKIE, make_token(user.id), httponly=True, samesite="lax", secure=COOKIE_SECURE,
                    max_age=SESSION_HOURS * 3600)
    return {"id": user.id, "username": user.username}


@app.post("/api/auth/register")
def register(c: Creds, resp: Response, db: Session = Depends(get_db)):
    if not ALLOW_SIGNUP: raise HTTPException(403, "Sign-up is turned off")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", c.username): raise HTTPException(400, "Use letters, digits, dot, dash or underscore")
    if db.scalar(select(User).where(User.username == c.username)): raise HTTPException(409, "That username is taken")
    u = User(username=c.username, password_hash=hash_password(c.password))
    db.add(u); db.flush()
    db.add(Project(owner_id=u.id, name=DEFAULT_PROJECT))
    db.commit()
    seed_demo_project(db, u)
    return _login_response(resp, u)


@app.post("/api/auth/login")
def login(c: Creds, resp: Response, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.username == c.username))
    if not u or not check_password(c.password, u.password_hash):
        raise HTTPException(401, "Wrong username or password")
    return _login_response(resp, u)


@app.post("/api/auth/logout")
def logout(resp: Response):
    resp.delete_cookie(COOKIE)
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "username": user.username, "allow_signup": ALLOW_SIGNUP}


@app.get("/api/auth/config")
def auth_config():
    return {"allow_signup": ALLOW_SIGNUP}


def _settings_out(user: User, warning: str | None = None):
    """What a trace will run with (Settings page and Trace tab). Never returns the key itself."""
    llm = llm_settings.resolve(user)
    own = llm_settings.decrypt(user.llm_key_enc)
    return {"provider": llm["provider"], "model": llm["model"], "framework": "LangChain Deep Agents",
            "api_key_set": llm["key_source"] != "none", "key_source": llm["key_source"],
            "own_key_last4": own[-4:] if own else None, "own_model": user.llm_model,
            "models": llm_settings.CLAUDE_MODELS, "default_model": llm_settings.DEFAULT_MODEL,
            "langsmith": TRACING_ON, "langsmith_project": os.getenv("LANGSMITH_PROJECT", "") if TRACING_ON else "",
            "warning": warning}


@app.get("/api/settings")
def settings(user: User = Depends(current_user)):
    return _settings_out(user)


class LlmIn(BaseModel):
    model: str | None = None
    api_key: str | None = Field(default=None, max_length=500)


@app.put("/api/settings/llm")
def save_llm(body: LlmIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    model = body.model or user.llm_model or llm_settings.DEFAULT_MODEL
    if model not in llm_settings.MODEL_IDS:
        raise HTTPException(400, "Pick one of the listed Claude models")
    warning = None
    key = (body.api_key or "").strip()
    if key:
        if not key.startswith("sk-ant-"):
            raise HTTPException(400, "That does not look like an Anthropic API key (they start with sk-ant-)")
        err = llm_settings.check_key(key, model)
        if err: raise HTTPException(400, err)
        user.llm_key_enc = llm_settings.encrypt(key)
    elif body.model and llm_settings.decrypt(user.llm_key_enc):
        err = llm_settings.check_key(llm_settings.decrypt(user.llm_key_enc), model)
        if err: warning = err
    user.llm_model = model
    db.commit()
    return _settings_out(user, warning)


@app.delete("/api/settings/llm/key")
def remove_llm_key(user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.llm_key_enc = None
    db.commit()
    return _settings_out(user)


# ------------------------------------------------------------------ projects
def _project(db, pid, user) -> Project:
    p = db.get(Project, pid)
    if not p or p.owner_id != user.id: raise HTTPException(404, "Project not found")
    return p


def _latest_trace(db, pid):
    return db.scalar(select(Trace).where(Trace.project_id == pid).order_by(Trace.id.desc()).limit(1))


def _trace_out(t: Trace | None, with_log=False):
    if not t: return None
    d = {"id": t.id, "mode": t.mode, "status": t.status, "step": t.step, "progress": t.progress, "repos": t.repos,
         "started_at": t.started_at, "finished_at": t.finished_at}
    if with_log: d["log"] = t.log
    return d


def _project_out(db, p: Project):
    t = _latest_trace(db, p.id)
    return {"id": p.id, "name": p.name, "created_at": p.created_at, "repo_count": len(p.repos),
            "last_trace": _trace_out(t)}


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)


@app.get("/api/projects")
def list_projects(user: User = Depends(current_user), db: Session = Depends(get_db)):
    ps = db.scalars(select(Project).where(Project.owner_id == user.id).order_by(Project.id)).all()
    if not ps:
        db.add(Project(owner_id=user.id, name=DEFAULT_PROJECT)); db.commit()
        ps = db.scalars(select(Project).where(Project.owner_id == user.id)).all()
    # the built-in demo first, then "My Project", then the user's other projects, oldest first
    def order(p):
        is_demo = p.name == DEMO_PROJECT or any(r.source_type == "demo" for r in p.repos)
        return (0 if is_demo else 1 if p.name == DEFAULT_PROJECT else 2, p.id)
    return [_project_out(db, p) for p in sorted(ps, key=order)]


@app.post("/api/projects")
def create_project(body: ProjectIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = Project(owner_id=user.id, name=body.name.strip())
    db.add(p); db.commit()
    return _project_out(db, p)


@app.patch("/api/projects/{pid}")
def rename_project(pid: int, body: ProjectIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _project(db, pid, user); p.name = body.name.strip(); db.commit()
    return _project_out(db, p)


@app.delete("/api/projects/{pid}")
def delete_project(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _project(db, pid, user)
    db.delete(p); db.commit()
    shutil.rmtree(pipeline.project_dir(pid), ignore_errors=True)
    return {"ok": True}


@app.get("/api/projects/{pid}")
def get_project(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _project(db, pid, user)
    out = _project_out(db, p)
    out["repos"] = [{"id": r.id, "name": r.name, "source_type": r.source_type, "source": r.source,
                     "status": r.status, "error": r.error} for r in p.repos]
    return out


# ------------------------------------------------------------------ repos
GH = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")


class GithubIn(BaseModel):
    urls: list[str]


def _unique_name(db, pid, base):
    name, i = pipeline.safe_name(base), 2
    while db.scalar(select(Repo).where(Repo.project_id == pid, Repo.name == name)):
        name = f"{pipeline.safe_name(base)}-{i}"; i += 1
    return name


@app.post("/api/projects/{pid}/repos/github")
def add_github(pid: int, body: GithubIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _project(db, pid, user)
    added, bad = [], []
    for raw in body.urls:
        url = raw.strip()
        if not url: continue
        m = GH.match(url)
        if not m: bad.append(url); continue
        db.add(Repo(project_id=pid, name=_unique_name(db, pid, m.group(2)), source_type="github",
                    source=f"https://github.com/{m.group(1)}/{m.group(2)}.git"))
        db.flush(); added.append(url)
    db.commit()
    if bad and not added: raise HTTPException(400, "Not GitHub repo links: " + ", ".join(bad))
    return {"added": added, "rejected": bad}


def _safe_extract(data: bytes, dest: Path):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        if not names: raise HTTPException(400, "The zip file is empty")
        # strip a single top-level folder (GitHub "Download ZIP" style)
        tops = {n.split("/", 1)[0] for n in z.namelist()}
        strip = len(tops) == 1 and all("/" in n for n in names)
        dest.mkdir(parents=True, exist_ok=True)
        root = dest.resolve()
        for info in z.infolist():
            if info.is_dir(): continue
            rel = info.filename.split("/", 1)[1] if strip else info.filename
            target = (dest / rel).resolve()
            if root not in target.parents: raise HTTPException(400, f"Unsafe path in zip: {info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


@app.post("/api/projects/{pid}/repos/upload")
async def upload_repos(pid: int, files: list[UploadFile] = File(...), user: User = Depends(current_user),
                       db: Session = Depends(get_db)):
    _project(db, pid, user)
    added = []
    for f in files:
        if not f.filename.lower().endswith(".zip"):
            raise HTTPException(400, f"{f.filename}: upload each repo as a .zip file")
        data = await f.read()
        name = _unique_name(db, pid, Path(f.filename).stem)
        dest = pipeline.repo_src(pid, name)
        if dest.exists(): shutil.rmtree(dest)
        _safe_extract(data, dest)
        db.add(Repo(project_id=pid, name=name, source_type="upload", source=f.filename, status="uploaded"))
        db.flush(); added.append(name)
    db.commit()
    return {"added": added}


@app.delete("/api/projects/{pid}/repos/{rid}")
def delete_repo(pid: int, rid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _project(db, pid, user)
    r = db.get(Repo, rid)
    if not r or r.project_id != pid: raise HTTPException(404, "Repo not found")
    shutil.rmtree(pipeline.repo_src(pid, r.name), ignore_errors=True)
    db.delete(r); db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ traces
class TraceIn(BaseModel):
    mode: str = "real"          # real | demo
    engine: str = "openwiki"    # openwiki | graphify (code graph + knowledge graph, no wiki)
    reuse_wikis: bool = True


def engine_of(mode: str) -> str:
    return "graphify" if (mode or "").startswith("graphify") else "openwiki"


@app.post("/api/projects/{pid}/trace")
def start_trace(pid: int, body: TraceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _project(db, pid, user)
    running = db.scalar(select(Trace).where(Trace.project_id == pid, Trace.status.in_(["queued", "running"])))
    if running: raise HTTPException(409, "A trace is already running for this project")
    if body.mode not in ("real", "demo") or body.engine not in ("openwiki", "graphify"):
        raise HTTPException(400, "Unknown mode or engine")
    demo = body.mode == "demo"
    mode = {("real", "openwiki"): "real", ("demo", "openwiki"): "demo",
            ("real", "graphify"): "graphify", ("demo", "graphify"): "graphify-demo"}[(body.mode, body.engine)]
    if demo and not (DEMO_DIR / ("graphify-ws" if body.engine == "graphify" else "ws")).exists():
        raise HTTPException(400, "Demo data is not installed")
    if not demo and not p.repos:
        raise HTTPException(400, "Add at least one repo first")
    llm = llm_settings.resolve(user)
    if not demo and llm["key_source"] == "none":
        raise HTTPException(400, "No API key: add your Anthropic API key under Settings first")
    repos = [{"name": r.name, "source_type": r.source_type, "source": r.source} for r in p.repos]
    t = Trace(project_id=pid, mode=mode, status="queued", step="Queued", repos=[r["name"] for r in repos],
              options={"reuse_wikis": body.reuse_wikis, "sources": repos, "engine": body.engine,
                       "llm": None if demo else {"provider": llm["provider"], "model": llm["model"],
                                                 "key_source": llm["key_source"]}})
    db.add(t); db.commit()
    if WORKER_MODE == "embedded":
        pipeline.start_trace(t.id, pid, repos, mode, body.reuse_wikis)
    # otherwise the worker container picks up the queued trace
    return _trace_out(t)


def _trace(db, tid, user) -> Trace:
    t = db.get(Trace, tid)
    if not t: raise HTTPException(404, "Trace not found")
    _project(db, t.project_id, user)
    return t


@app.get("/api/projects/{pid}/traces")
def list_traces(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _project(db, pid, user)
    return [_trace_out(t) for t in db.scalars(select(Trace).where(Trace.project_id == pid).order_by(Trace.id.desc()).limit(20))]


@app.get("/api/traces/{tid}")
def get_trace(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _trace_out(_trace(db, tid, user), with_log=True)


def _results(db, tid):
    return {r.kind: r.data for r in db.scalars(select(TraceResult).where(TraceResult.trace_id == tid))}


def _decisions(db, tid):
    return {d.item_key: {**d.choice, "note": d.note, "at": d.decided_at.isoformat()}
            for d in db.scalars(select(Decision).where(Decision.trace_id == tid))}


@app.get("/api/traces/{tid}/view")
def trace_view(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = _trace(db, tid, user)
    if t.status != "done": raise HTTPException(409, "This trace has not finished")
    res = _results(db, tid)
    view = build_view(res, _decisions(db, tid))
    view["repos"] = t.repos
    view["engine"] = engine_of(t.mode)
    view["reports"] = {"service_map_md": (res.get("service_map_md") or {}).get("text"),
                       "verification_md": (res.get("verification_md") or {}).get("text")}
    return view


class DecisionIn(BaseModel):
    key: str
    service: str | None = None
    endpoint: str | None = None
    none: bool = False
    note: str | None = None


@app.post("/api/traces/{tid}/decisions")
def decide(tid: int, body: DecisionIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _trace(db, tid, user)
    choice = {"none": True} if body.none else {"service": body.service, "endpoint": body.endpoint}
    d = db.scalar(select(Decision).where(Decision.trace_id == tid, Decision.item_key == body.key))
    if d: d.choice, d.note, d.user_id, d.decided_at = choice, body.note, user.id, datetime.now(timezone.utc)
    else: db.add(Decision(trace_id=tid, item_key=body.key, choice=choice, note=body.note, user_id=user.id))
    db.commit()
    return {"ok": True}


@app.delete("/api/traces/{tid}/decisions")
def undo_decision(tid: int, key: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _trace(db, tid, user)
    d = db.scalar(select(Decision).where(Decision.trace_id == tid, Decision.item_key == key))
    if d: db.delete(d); db.commit()
    return {"ok": True}


@app.get("/api/traces/{tid}/export")
def trace_export(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Download for LLM: a zip with llm-context.md, the reviewed graph, the raw outputs and the wikis."""
    t = _trace(db, tid, user)
    if t.status != "done": raise HTTPException(409, "This trace has not finished")
    res = _results(db, tid)
    view = build_view(res, _decisions(db, tid))
    view["repos"] = t.repos
    p = db.get(Project, t.project_id)
    data = export.build_zip(view, pipeline.workspace(tid), p.name, tid)
    fname = re.sub(r"[^A-Za-z0-9_.-]+", "-", f"{p.name}-trace-{tid}-llm").strip("-") + ".zip"
    return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{fname}"'})


# ------------------------------------------------------------------ wiki
def _wiki_root(tid, repo):
    return pipeline.workspace(tid) / pipeline.safe_name(repo) / "openwiki"


@app.get("/api/traces/{tid}/repos/{repo}/wiki/tree")
def wiki_tree(tid: int, repo: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _trace(db, tid, user)
    root = _wiki_root(tid, repo)
    if not root.exists(): raise HTTPException(404, "No wiki for this repo")
    return wiki.tree(root)


@app.get("/api/traces/{tid}/repos/{repo}/wiki/page")
def wiki_page(tid: int, repo: str, path: str = "index.md", user: User = Depends(current_user), db: Session = Depends(get_db)):
    _trace(db, tid, user)
    try:
        return wiki.page(_wiki_root(tid, repo), path.split("#")[0] or "index.md")
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, f"Page not found: {path}")


# ------------------------------------------------------------------ code + knowledge graph (Graphify traces)
CODE_EXT_SKIP = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".jar", ".class", ".woff", ".woff2", ".ttf", ".eot", ".zip",
                 ".gz", ".pdf", ".svg", ".map", ".lock"}
CODE_DIR_SKIP = {".git", "node_modules", "vendor", "graphify-out", "openwiki", "target", "build", "dist", "__pycache__"}


def _code_root(db, t: Trace, repo: str) -> Path:
    root = pipeline.repo_src(t.project_id, pipeline.safe_name(repo))
    if not root.is_dir(): raise HTTPException(404, "The code for this repo is not on the server")
    return root.resolve()


@app.get("/api/traces/{tid}/repos/{repo}/code/tree")
def code_tree(tid: int, repo: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    root = _code_root(db, _trace(db, tid, user), repo)
    files = []
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in CODE_DIR_SKIP and not d.startswith("."))
        for f in sorted(fns):
            if Path(f).suffix.lower() in CODE_EXT_SKIP or f.startswith(".mri"): continue
            files.append(str((Path(dp) / f).relative_to(root)).replace(os.sep, "/"))
            if len(files) >= 3000: return {"files": files, "truncated": True}
    return {"files": files, "truncated": False}


@app.get("/api/traces/{tid}/repos/{repo}/code")
def code_file(tid: int, repo: str, path: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    root = _code_root(db, _trace(db, tid, user), repo)
    f = (root / path.split("#")[0]).resolve()
    if root not in f.parents or not f.is_file(): raise HTTPException(404, f"File not found: {path}")
    if f.stat().st_size > 2_000_000: raise HTTPException(413, "File too large to show")
    return {"path": str(f.relative_to(root)).replace(os.sep, "/"), "text": f.read_text(errors="replace")}


@app.get("/api/traces/{tid}/repos/{repo}/kg")
def kg_overlay(tid: int, repo: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _trace(db, tid, user)
    ws, name = pipeline.workspace(tid), pipeline.safe_name(repo)
    out = {"overlay": None, "seeds": None, "graph": None}
    for k, p in (("overlay", ws / name / "kg" / "overlay.json"), ("seeds", ws / "seeds" / f"{name}.json")):
        if p.exists(): out[k] = json.loads(p.read_text())
    g = ws / name / "graphify-out" / "graph.json"
    if g.exists():
        d = json.loads(g.read_text())
        out["graph"] = {"nodes": len(d.get("nodes", [])), "edges": len(d.get("edges", d.get("links", []))),
                        "html": (ws / name / "graphify-out" / "graph.html").exists()}
    if not any(out.values()): raise HTTPException(404, "No knowledge graph for this repo")
    return out


@app.get("/api/traces/{tid}/repos/{repo}/graph.html")
def graph_html(tid: int, repo: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _trace(db, tid, user)
    f = pipeline.workspace(tid) / pipeline.safe_name(repo) / "graphify-out" / "graph.html"
    if not f.exists(): raise HTTPException(404, "No code graph picture for this repo")
    # Graphify's page loads vis-network from unpkg.com; point it at the copy bundled with the app so it works offline
    html = VIS_CDN.sub("/api/vendor/vis-network.min.js", f.read_text(errors="replace"))
    html = re.sub(r'\s+integrity="sha\d+-[^"]*"', "", html)   # the bundled copy may be a different build than the hash
    return Response(html, media_type="text/html")


VIS_CDN = re.compile(r"https?://[^\"' ]*/vis-network(@[^/\"']*)?/[^\"' ]*vis-network(\.min)?\.js")
VIS_JS = Path(__file__).parent / "static" / "vis-network.min.js"   # vis-network 9.1.6 (MIT / Apache-2.0)


@app.get("/api/vendor/vis-network.min.js", include_in_schema=False)
def vis_network_js():
    return FileResponse(VIS_JS, media_type="application/javascript", headers={"Cache-Control": "public, max-age=604800"})


# ------------------------------------------------------------------ frontend
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"): raise HTTPException(404)
        f = (FRONTEND_DIST / full_path).resolve()
        if full_path and f.is_file() and FRONTEND_DIST in f.parents:
            return FileResponse(f)
        return FileResponse(FRONTEND_DIST / "index.html")
