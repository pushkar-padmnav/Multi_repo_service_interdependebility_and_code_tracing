"""Runs one of our skills with LangChain Deep Agents.

Each skill step is one Deep Agents run:
  * the model comes from LLM_PROVIDER / LLM_MODEL (default Anthropic Claude) and the matching API key
  * the agent's file tools are limited to the step's working folder (FilesystemBackend, virtual_mode=True)
  * the skills are copied into <workdir>/skills/ and loaded with create_deep_agent(skills=["/skills/"])
  * instead of a shell, the agent gets one tool, run_skill_script, which can only run the Python scripts
    that ship inside the skills (match.py, verify.py, compare_payloads.py)
  * with LANGSMITH_API_KEY set, every run is traced to LangSmith, tagged with the trace id and step
"""
import json
import shlex
import subprocess
import sys
from pathlib import Path

from .config import LLM_MAX_TOKENS, LLM_MODEL, LLM_PROVIDER, LLM_RECURSION_LIMIT, SCRIPT_TIMEOUT_SEC

# our provider names (same names OpenWiki uses) -> LangChain init_chat_model provider
LC_PROVIDER = {
    "anthropic": "anthropic",
    "openai": "openai",
    "gemini": "google_genai",
    "openrouter": "openrouter",
    "bedrock": "bedrock_converse",
    "mistral": "mistralai",
    "openai-compatible": "openai",
}

MODEL_ERROR_HINTS = ("authentication", "invalid x-api-key", "api key", "401", "403", "credit balance",
                     "rate limit", "rate_limit", "429", "overloaded", "quota", "insufficient")


class ModelError(RuntimeError):
    """The model provider refused the run (bad key, no credit, rate limit)."""


def model_label(llm: dict | None = None) -> str:
    llm = llm or {}
    return f"{llm.get('provider') or LLM_PROVIDER}:{llm.get('model') or LLM_MODEL}"


def make_model(llm: dict | None = None):
    """llm (from llm_settings.resolve) picks the provider/model and may carry the user's own API key.
    The key is passed to this model object only, never put in os.environ, so parallel runs stay separate."""
    from langchain.chat_models import init_chat_model
    llm = llm or {}
    name, model = llm.get("provider") or LLM_PROVIDER, llm.get("model") or LLM_MODEL
    provider = LC_PROVIDER.get(name, name)
    kw = {"max_tokens": LLM_MAX_TOKENS} if LLM_MAX_TOKENS else {}
    if llm.get("api_key"):
        kw["api_key"] = llm["api_key"]
    if name == "openai-compatible":
        import os
        kw["base_url"] = os.getenv("OPENAI_COMPATIBLE_BASE_URL") or os.getenv("OPENAI_BASE_URL")
        kw["api_key"] = os.getenv("OPENAI_COMPATIBLE_API_KEY") or os.getenv("OPENAI_API_KEY")
    return init_chat_model(model, model_provider=provider, **kw)


def _script_tool(workdir: Path, skills_root: Path, logf):
    def run_skill_script(skill: str, script: str, arguments: list[str]) -> str:
        """Run a Python script that ships with a skill, inside the working folder.

        skill: the skill folder name, e.g. "openwiki-service-map".
        script: the script file under that skill's scripts/ folder, e.g. "match.py".
        arguments: the script's arguments, with paths relative to the working folder,
              e.g. ["service-inventory/services.json", "payloads", "-o", "service-map/match.json"].
        Returns the script's exit code and output.
        """
        path = (skills_root / skill / "scripts" / script).resolve()
        if skills_root.resolve() not in path.parents or path.suffix != ".py" or not path.exists():
            return f"error: no script {script!r} in skill {skill!r}"
        clean = []
        for a in arguments:
            a = str(a)
            # the skill docs write "<this skill>/scripts/x.py"; tolerate skill-relative and /-rooted paths
            if a.startswith("/"): a = a.lstrip("/")
            if ".." in Path(a).parts: return f"error: argument {a!r} leaves the working folder"
            clean.append(a)
        cmd = [sys.executable, "-I", str(path), *clean]
        logf.write(f"\n$ {skill}/scripts/{script} {shlex.join(clean)}\n"); logf.flush()
        try:
            p = subprocess.run(cmd, cwd=str(workdir), capture_output=True, text=True, timeout=SCRIPT_TIMEOUT_SEC)
        except subprocess.TimeoutExpired:
            return "error: script timed out"
        out = (p.stdout + ("\n" + p.stderr if p.stderr else ""))[-20000:]
        logf.write(out[-3000:] + f"\n[exit {p.returncode}]\n"); logf.flush()
        return f"exit code {p.returncode}\n{out}"
    return run_skill_script


SYSTEM = """You run inside an automated pipeline. No user is available for questions: make the best documented
choice and record open questions in the output files, as the skill says.

Your files live in a working folder that appears to you as "/". Use the file tools (ls, read_file, glob, grep,
write_file, edit_file) for everything. There is no shell. When a skill says to run one of its scripts
(for example "python3 <this skill>/scripts/match.py ..."), call the run_skill_script tool with the skill name,
the script name and the arguments instead; give paths relative to the working folder, without a leading "/".
Write every output file the skill asks for before you finish."""


GRAPH_SYSTEM = """

Graphify mode: you see source code only through two extra tools. When a skill writes a command such as
`gw code <id>` or `gw -r orders node <id>`, call the gw tool with command="code <id>" (or "-r orders node <id>").
When it writes `kg route --method ...`, call the kg tool with command="route --method ...". When it writes
`skill-script <skill> <script> <args...>`, call run_skill_script with that skill, script and arguments.
Call one command per tool call."""


def run_skill(prompt: str, workdir: Path, logfile: Path, *, step: str, trace_id: int, llm: dict | None = None,
              graph: dict | None = None) -> None:
    """Run one skill step. Skills must already be in <workdir>/skills/<name>/.
    graph = {"src": <source root>, "repo": <default repo or None>} adds the Graphify gw / kg tools."""
    from deepagents import create_deep_agent
    from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend

    logfile.parent.mkdir(parents=True, exist_ok=True)
    with open(logfile, "a", encoding="utf-8") as logf:
        logf.write(f"\n=== {step} with Deep Agents, model {model_label(llm)} ===\n{prompt}\n"); logf.flush()
        fs = FilesystemBackend(root_dir=str(workdir.resolve()), virtual_mode=True)
        # keep Deep Agents' own scratch data (large tool results, history offload) out of the working folder
        backend = CompositeBackend(default=fs, routes={"/large_tool_results/": StateBackend(),
                                                       "/conversation_history/": StateBackend()})
        tools = [_script_tool(workdir, workdir / "skills", logf)]
        if graph:
            from .graphify.tools import graph_tools
            tools += graph_tools(workdir, graph["src"], graph.get("repo"), logf)
        agent = create_deep_agent(
            model=make_model(llm),
            tools=tools,
            system_prompt=SYSTEM + (GRAPH_SYSTEM if graph else ""),
            skills=["/skills/"],
            backend=backend,
            name=f"mri-{step}",
        )
        config = {
            "recursion_limit": LLM_RECURSION_LIMIT,
            "run_name": f"trace {trace_id} · {step}",
            "tags": ["multirepo", f"trace-{trace_id}", step],
            "metadata": {"trace_id": trace_id, "step": step, "model": model_label(llm)},
        }
        try:
            for update in agent.stream({"messages": [{"role": "user", "content": prompt}]}, config=config,
                                       stream_mode="updates"):
                _log_update(logf, update)
        except Exception as e:  # provider errors come through as many exception types
            msg = str(e)
            if any(h in msg.lower() for h in MODEL_ERROR_HINTS):
                raise ModelError(f"The model provider ({model_label(llm)}) refused the run: {msg[:300]}. "
                                 "Check the API key (Settings, or .env), credit and rate limits, then run the trace again; "
                                 "existing wikis are reused.") from e
            raise


def _log_update(logf, update):
    """Write a short line per tool call / tool result / final answer, so the trace log is readable."""
    try:
        for node, val in (update or {}).items():
            msgs = (val or {}).get("messages") if isinstance(val, dict) else None
            if not msgs: continue
            if not isinstance(msgs, list): msgs = [msgs]
            for m in msgs:
                kind = getattr(m, "type", "")
                if kind == "ai":
                    for tc in getattr(m, "tool_calls", None) or []:
                        args = json.dumps(tc.get("args", {}), ensure_ascii=False)
                        logf.write(f"  -> {tc.get('name')} {args[:200]}\n")
                    text = m.content if isinstance(m.content, str) else " ".join(
                        c.get("text", "") for c in m.content if isinstance(c, dict))
                    if text.strip() and not getattr(m, "tool_calls", None):
                        logf.write(f"  [answer] {text.strip()[:1500]}\n")
                elif kind == "tool":
                    body = str(m.content)
                    if body.startswith("Error") or body.startswith("error"):
                        logf.write(f"  <- {getattr(m, 'name', '')} {body[:200]}\n")
        logf.flush()
    except Exception:
        pass
