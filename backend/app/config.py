import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # backend/
ROOT_DIR = BASE_DIR.parent                                   # repo root

# load ROOT/.env (KEY=VALUE lines) without overriding real environment variables
_env = ROOT_DIR / ".env"
if _env.exists():
    for _line in _env.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

def _database_url() -> str:
    """DATABASE_URL if set; otherwise built from POSTGRES_* parts, URL-escaped so passwords may contain @ : / # etc."""
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    from urllib.parse import quote
    user = quote(os.getenv("POSTGRES_USER", "mri"), safe="")
    password = quote(os.getenv("POSTGRES_PASSWORD", "mri"), safe="")
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    name = quote(os.getenv("POSTGRES_DB", "mri"), safe="")
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{name}"


DATABASE_URL = _database_url()
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-.env")
SESSION_HOURS = int(os.getenv("SESSION_HOURS", "24"))
DATA_DIR = Path(os.getenv("DATA_DIR", str(ROOT_DIR / "data"))).resolve()
SKILLS_DIR = Path(os.getenv("SKILLS_DIR", str(ROOT_DIR / "skills"))).resolve()
DEMO_DIR = Path(os.getenv("DEMO_DIR", str(ROOT_DIR / "demo"))).resolve()
FRONTEND_DIST = Path(os.getenv("FRONTEND_DIST", str(ROOT_DIR / "frontend" / "dist"))).resolve()

OPENWIKI_BIN = os.getenv("OPENWIKI_BIN", "openwiki")
GIT_BIN = os.getenv("GIT_BIN", "git")
PARALLEL_REPOS = int(os.getenv("PARALLEL_REPOS", "2"))
STEP_TIMEOUT_SEC = int(os.getenv("STEP_TIMEOUT_SEC", "3600"))
SCRIPT_TIMEOUT_SEC = int(os.getenv("SCRIPT_TIMEOUT_SEC", "600"))
# embedded: traces run inside the web server process (local dev); external: a separate `worker` process runs them
WORKER_MODE = os.getenv("WORKER_MODE", "embedded")

# ---- model (LangChain Deep Agents, for OpenWiki and the 4 skills)
# Provider names follow OpenWiki: anthropic (default), openai, gemini, openrouter, bedrock, mistral, openai-compatible
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic")
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-5-5")
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "16000") or 0)
LLM_RECURSION_LIMIT = int(os.getenv("LLM_RECURSION_LIMIT", "1000"))
OPENWIKI_PAGE_CONCURRENCY = os.getenv("OPENWIKI_PAGE_CONCURRENCY", "2")

# ---- LangSmith tracing: set LANGSMITH_API_KEY to turn it on
LANGSMITH_PROJECT = os.getenv("LANGSMITH_PROJECT", "multirepo-interdependency")
if os.getenv("LANGSMITH_API_KEY"):
    os.environ.setdefault("LANGSMITH_TRACING", "true")
    os.environ.setdefault("LANGSMITH_PROJECT", LANGSMITH_PROJECT)
TRACING_ON = bool(os.getenv("LANGSMITH_API_KEY")) and os.getenv("LANGSMITH_TRACING", "true").lower() == "true"


def OPENWIKI_ENV(llm: dict | None = None) -> dict:
    """Environment for a headless `openwiki --init -p` run: provider, model and tracing from our settings.
    llm (from llm_settings.resolve) overrides provider/model and supplies the user's own API key for this run only."""
    env = {
        "OPENWIKI_PROVIDER": (llm or {}).get("provider") or LLM_PROVIDER,
        "OPENWIKI_MODEL_ID": (llm or {}).get("model") or LLM_MODEL,
        "OPENWIKI_PAGE_CONCURRENCY": OPENWIKI_PAGE_CONCURRENCY,
        "OPENWIKI_CONFIG_DIR": str(DATA_DIR / "openwiki-config"),
        "OPENWIKI_TELEMETRY_DISABLED": "1",
        "CI": "1",
    }
    if TRACING_ON:
        env.update({"LANGCHAIN_TRACING_V2": "true", "LANGCHAIN_PROJECT": LANGSMITH_PROJECT})
    else:
        env.update({"LANGCHAIN_TRACING_V2": "false"})
    if llm and llm.get("api_key") and env["OPENWIKI_PROVIDER"] == "anthropic":
        env["ANTHROPIC_API_KEY"] = llm["api_key"]
    return env


ADMIN_USER = os.getenv("ADMIN_USER", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
ALLOW_SIGNUP = os.getenv("ALLOW_SIGNUP", "true").lower() == "true"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

DATA_DIR.mkdir(parents=True, exist_ok=True)
