"""Command-line front end for mri_graph: `gw ...` reads the graph, `kg ...` writes the overlay."""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from . import mri_graph as M
except ImportError:
    import mri_graph as M


def gw(argv):
    ap = argparse.ArgumentParser(prog="gw", description="read a repo's code graph")
    ap.add_argument("-r", "--repo")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("repos")
    sp.add_parser("seeds")
    p = sp.add_parser("node"); p.add_argument("id")
    p = sp.add_parser("code"); p.add_argument("id"); p.add_argument("--from", dest="from_line", type=int)
    p = sp.add_parser("file"); p.add_argument("path"); p.add_argument("--from", dest="from_line", type=int)
    p = sp.add_parser("find"); p.add_argument("text", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "repos": return "\n".join(M.repos())
    if a.cmd == "seeds": return M.seeds(a.repo)
    if a.cmd == "node": return M.node(a.id, a.repo)
    if a.cmd == "code": return M.code(a.id, a.repo, a.from_line)
    if a.cmd == "file": return M.file(a.path, a.repo, a.from_line)
    if a.cmd == "find": return M.find(" ".join(a.text), a.repo)


def kg(argv):
    ap = argparse.ArgumentParser(prog="kg", description="add what you found to the repo's knowledge graph")
    ap.add_argument("-r", "--repo")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("service"); p.add_argument("--name"); p.add_argument("--kind", default="http-api",
        choices=["http-api", "web-frontend", "worker", "grpc-service", "other"]); p.add_argument("--language")
    p.add_argument("--framework"); p.add_argument("--hostname", action="append", default=[]); p.add_argument("--port", action="append", default=[],
        help="PORT or PORT:listen|published|service"); p.add_argument("--evidence", action="append", required=True); p.add_argument("--notes")
    p = sp.add_parser("route"); p.add_argument("--method", required=True); p.add_argument("--path", required=True)
    p.add_argument("--handler"); p.add_argument("--evidence", action="append", required=True); p.add_argument("--protocol", default="http")
    p.add_argument("--summary"); p.add_argument("--service")
    p = sp.add_parser("call"); p.add_argument("--method", required=True); p.add_argument("--host"); p.add_argument("--path")
    p.add_argument("--url-source", default="literal"); p.add_argument("--target"); p.add_argument("--handler")
    p.add_argument("--chain", default=""); p.add_argument("--evidence", action="append", required=True); p.add_argument("--protocol", default="http")
    p.add_argument("--body-url", action="append", default=[], help="FIELD=URL carried in the request body")
    p.add_argument("--request-field"); p.add_argument("--purpose"); p.add_argument("--service")
    p = sp.add_parser("queue"); p.add_argument("--direction", required=True); p.add_argument("--destination", required=True)
    p.add_argument("--broker", default="rabbitmq"); p.add_argument("--routing-key"); p.add_argument("--exchange")
    p.add_argument("--message-type"); p.add_argument("--handler"); p.add_argument("--evidence", action="append", required=True); p.add_argument("--service")
    p = sp.add_parser("infra"); p.add_argument("--kind", required=True, choices=["database", "cache", "broker", "tracing", "storage", "other"])
    p.add_argument("--name", required=True); p.add_argument("--technology"); p.add_argument("--evidence", action="append", required=True); p.add_argument("--service")
    p = sp.add_parser("seed-done"); p.add_argument("seed"); p.add_argument("--verdict", required=True); p.add_argument("--note")
    sp.add_parser("show")
    a = ap.parse_args(argv)
    if a.cmd == "service": return M.kg_service(a.repo, a.name, a.kind, a.language, a.framework, a.hostname, a.port, a.evidence, a.notes)
    if a.cmd == "route": return M.kg_route(a.repo, a.method, a.path, a.handler, a.evidence, a.protocol, a.summary, a.service)
    if a.cmd == "call":
        bu = dict(x.split("=", 1) for x in a.body_url)
        return M.kg_call(a.repo, a.method, a.host, a.path, a.url_source, a.target, a.handler,
                         [c for c in a.chain.split(",") if c], a.evidence, a.protocol, bu, a.purpose, a.request_field, a.service)
    if a.cmd == "queue": return M.kg_queue(a.repo, a.direction, a.destination, a.broker, a.routing_key, a.exchange, a.message_type, a.handler, a.evidence, a.service)
    if a.cmd == "infra": return M.kg_infra(a.repo, a.kind, a.name, a.technology, a.evidence, a.service)
    if a.cmd == "seed-done": return M.kg_seed_done(a.seed, a.verdict, a.note, a.repo)
    if a.cmd == "show": return M.kg_show(a.repo)


if __name__ == "__main__":
    which = sys.argv[1]
    try:
        print((gw if which == "gw" else kg)(sys.argv[2:]))
    except (ValueError, FileNotFoundError) as e:
        print(f"error: {e}"); sys.exit(2)
