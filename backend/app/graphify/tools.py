"""The gw / kg commands as LangChain tools for Deep Agents.

Skills say `gw <args>` and `kg <args>`; the agent calls the gw / kg tool with command="<args>".
The agent's file view is the trace workspace (no source code in it); source is read only through gw.
"""
import contextlib
import io
import shlex

from . import cli, mri_graph as M


def _run(fn, ws, src, repo, command, logf=None):
    argv = shlex.split(command or "")
    if repo and "-r" not in argv and "--repo" not in argv:
        argv = ["-r", repo] + argv
    err = io.StringIO()
    try:
        with M.using(ws, src), contextlib.redirect_stderr(err):
            out = fn(argv)
    except SystemExit:
        out = "error: bad arguments\n" + err.getvalue()[-1500:]
    except (ValueError, FileNotFoundError, KeyError) as e:
        out = f"error: {e}"
    out = str(out)
    if logf:
        logf.write(f"\n$ {fn.__name__} {command}\n{out[:1500]}\n"); logf.flush()
    return out[:30000]


def graph_tools(ws, src, repo=None, logf=None):
    def gw(command: str) -> str:
        """Read a repo's code graph (Graphify) and the code its nodes point to. command is what follows `gw`
        in the skill, e.g. "seeds", "node newOrder", "code src_main_java_works~_neworder", "code api_user_index --from 180",
        "file docker-compose.yml", "find getPaymentUri", "-r orders node newOrder" (another repo)."""
        return _run(cli.gw, ws, src, repo, command, logf)

    def kg(command: str) -> str:
        """Write what you found into a repo's knowledge graph. command is what follows `kg` in the skill, e.g.
        'route --method POST --path /orders --handler newOrder --evidence src/main/java/.../OrdersController.java:50',
        'call --method POST --host payment --path /paymentAuth --url-source config --handler newOrder --evidence src/.../X.java:12',
        'queue --direction publishes --destination shipping-task --handler h --evidence src/.../Y.java:40',
        'service --name orders --hostname orders --port 80:listen --evidence docker-compose.yml:4',
        'seed-done <seed id> --verdict network', 'show'."""
        return _run(cli.kg, ws, src, repo, command, logf)

    return [gw, kg]
