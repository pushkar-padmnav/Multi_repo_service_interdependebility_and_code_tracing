#!/usr/bin/env python3
"""Step 3 (deterministic): turn every repo's knowledge-graph overlay into service-inventory/services.json
(the same schema the OpenWiki path writes), plus services.md and a coverage report.

usage: kg_inventory.py [-o service-inventory]      (run in the workspace folder)
Evidence: page = "<file>#L<n>" (opens the code at that line), code = "repo://<file>#L<n>".
"""
import argparse, json, re
from datetime import datetime, timezone
from pathlib import Path

OPS = re.compile(r"^/(health|healthz|metrics|prometheus|ready|live)(/|$)", re.I)
ap = argparse.ArgumentParser(); ap.add_argument("-o", "--out", default="service-inventory"); a = ap.parse_args()
ws = Path("."); out = ws / a.out; out.mkdir(exist_ok=True)


def ev(lst):
    return [{"page": f"{e['file']}#{e['lines']}", "code": f"repo://{e['file']}#{e['lines']}"} for e in lst or []]


repos = sorted(p.parent.parent.name for p in ws.glob("*/graphify-out/graph.json"))
inv = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": "graphify-kg", "repos": repos,
       "services": [], "libraries": [], "unclassified": [], "open_questions": []}
coverage = {}
for r in repos:
    op = ws / r / "kg" / "overlay.json"
    seeds = json.load(open(ws / "seeds" / f"{r}.json"))["seeds"] if (ws / "seeds" / f"{r}.json").exists() else []
    o = json.load(open(op)) if op.exists() else {"nodes": [], "seed_verdicts": []}
    done = {v["seed"] for v in o.get("seed_verdicts", [])}
    missing = [s["id"] for s in seeds if s["id"] not in done]
    coverage[r] = {"seeds": len(seeds), "with_verdict": len(seeds) - len(missing), "missing": missing}
    for m in missing:
        inv["open_questions"].append(f"{r}: seed {m} was not walked")
    svc_nodes = [n for n in o["nodes"] if n["type"] == "service"]
    if not svc_nodes:
        if any(n["type"] in ("route", "call", "queue") for n in o["nodes"]):
            svc_nodes = [{"name": r, "kind": "other", "hostnames": [], "ports": [], "evidence": [], "notes": ["service node missing"]}]
        else:
            inv["unclassified"].append({"repo": r, "reason": "the graph walk found no routes, calls or queues"})
            continue
    for s in svc_nodes:
        name = s.get("name") or r
        mine = [n for n in o["nodes"] if n["type"] != "service" and (n.get("service") in (name, r, None) or len(svc_nodes) == 1)]
        serves, ops = [], []
        for n in [n for n in mine if n["type"] == "route"]:
            if OPS.search(n.get("path") or ""):
                ops.append(f"{n['method']} {n['path']}"); continue
            serves.append({"protocol": n.get("protocol") or "http", "method": n.get("method"), "path": n.get("path"),
                           "summary": n.get("summary") or "", "handler": n.get("handler"), "evidence": ev(n["evidence"]), "confidence": "evidenced"})
        calls = []
        for n in [n for n in mine if n["type"] == "call"]:
            c = {"target": "runtime" if n["url_source"] == "runtime" else n["target"], "url_source": n["url_source"],
                 "protocol": n.get("protocol") or "http", "method": n.get("method"), "path": n.get("path"),
                 "purpose": n.get("purpose") or "", "handler": n.get("handler"), "chain": n.get("chain", []),
                 "evidence": ev(n["evidence"]), "confidence": "evidenced"}
            if n.get("request_field"): c["request_field"] = n["request_field"]
            if n.get("body_urls"): c["body_urls"] = n["body_urls"]
            calls.append(c)
        msgs = [{"direction": n["direction"], "broker": n.get("broker") or "unknown", "destination": n["destination"],
                 "routing_key": n.get("routing_key"), "exchange": n.get("exchange"), "message_type": n.get("message_type"),
                 "handler": n.get("handler"), "evidence": ev(n["evidence"]), "confidence": "evidenced"}
                for n in mine if n["type"] == "queue"]
        infra = [{"kind": n.get("kind") or "other", "name": n["name"], "technology": n.get("technology"), "evidence": ev(n["evidence"])}
                 for n in mine if n["type"] == "infra"]
        svc = {"id": f"{r}/{name}", "repo": r, "name": name, "kind": s.get("kind") or "other", "language": s.get("language"),
               "framework": s.get("framework"), "hostnames": s.get("hostnames", []), "ports": s.get("ports", []),
               "serves": serves, "ops_endpoints": ops, "calls": calls, "messaging": msgs, "infra": infra,
               "notes": s.get("notes", []), "evidence": ev(s.get("evidence")) or [{"page": "graphify-out/graph.json"}]}
        if not svc["hostnames"] and svc["kind"] != "web-frontend" and serves:
            inv["open_questions"].append(f"{r}: no hostname stated in this repo for {name}")
        inv["services"].append(svc)

(out / "services.json").write_text(json.dumps(inv, indent=1))
(out / "coverage.json").write_text(json.dumps(coverage, indent=1))
md = ["# Service inventory (Graphify knowledge graph)", "", "| Repo | Service | Hostnames | Ports | Endpoints | Outbound targets | Queues |", "|---|---|---|---|---|---|---|"]
for s in inv["services"]:
    md.append(f"| {s['repo']} | {s['name']} | {', '.join(s['hostnames']) or '-'} | {', '.join(str(p['port']) for p in s['ports']) or '-'} | "
              f"{len(s['serves'])} | {', '.join(sorted({c['target'] for c in s['calls']})) or '-'} | "
              f"{', '.join(m['direction'] + ' ' + m['destination'] for m in s['messaging']) or '-'} |")
for s in inv["services"]:
    md += ["", f"## {s['id']}", ""] + [f"- serves `{x['method']} {x['path']}` ({x['evidence'][0]['page']})" for x in s["serves"]] \
          + [f"- calls `{x['method']} {x['target']}` [{x['url_source']}] ({x['evidence'][0]['page']})" for x in s["calls"]] \
          + [f"- {m['direction']} `{m['destination']}` ({m['evidence'][0]['page']})" for m in s["messaging"]]
md += ["", "## Open questions", ""] + [f"- {q}" for q in inv["open_questions"]]
(out / "services.md").write_text("\n".join(md) + "\n")
tot = lambda k: sum(len(s[k]) for s in inv["services"])
print(f"repos {len(repos)}, services {len(inv['services'])}, endpoints {tot('serves')}, calls {tot('calls')}, "
      f"queues {tot('messaging')}, open questions {len(inv['open_questions'])}, unwalked seeds "
      f"{sum(len(c['missing']) for c in coverage.values())}")
