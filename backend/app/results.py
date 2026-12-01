"""Turns the raw skill outputs into one view model for the UI."""
import re
from collections import defaultdict


def _norm(p):
    return re.sub(r"\{[^}]*\}", "{}", (p or "").split("?")[0].rstrip("/").lower())


def call_key(caller, method, target, path):
    return f"{caller}|{(method or '').upper()}|{target or ''}|{path or ''}"


rank = {"proven": 3, "verified": 3, "corrected": 2, "likely": 2, "inferred": 1, "candidate": 1}


def build_view(res: dict, decisions: dict) -> dict:
    inv = res.get("services") or {}
    graph = res.get("graph") or {"nodes": [], "edges": []}
    ver = res.get("verification") or {}
    items = (res.get("payloads") or {}).get("items", [])

    services = {s["id"]: s for s in inv.get("services", [])}
    serves = defaultdict(list); calls_p = defaultdict(list); msgs = defaultdict(list)
    for it in items:
        k = it.get("kind")
        if k == "serves": serves[it["service_id"]].append(it)
        elif k == "calls": calls_p[it["service_id"]].append(it)
        elif k == "messaging": msgs[it["service_id"]].append(it)

    def find_ep(sid, endpoint):
        if not endpoint: return None
        meth, _, path = endpoint.partition(" ")
        for e in serves.get(sid, []):
            if (e.get("method") or "").upper() == meth.upper() and _norm(e.get("path")) == _norm(path):
                return e
        return None

    def find_call(sid, method, target, path):
        hits = [c for c in calls_p.get(sid, []) if (c.get("method") or "").upper() == (method or "").upper()
                and _norm(c.get("path")) == _norm(path)]
        exact = [c for c in hits if target and c.get("target") == target]
        return (exact or hits or [None])[0]

    def ev_of(sid, kind, method, path):
        s = services.get(sid) or {}
        for e in s.get(kind, []):
            if (e.get("method") or "").upper() == (method or "").upper() and _norm(e.get("path")) == _norm(path):
                return e.get("evidence", [])
        return []

    # verification per call
    ver_by_key = {}
    for v in ver.get("mapped", []):
        ver_by_key[call_key(v.get("caller"), v.get("method"), v.get("target"), v.get("path"))] = v

    # ---- edges (apply human decisions); every call is also listed as a relation for the review page
    edges = {}
    relations = []
    for e in graph.get("edges", []):
        for c in e.get("calls", []):
            key = call_key(e["from"], c.get("method"), c.get("caller_target"), c.get("caller_path"))
            to, endpoint = e["to"], c.get("endpoint")
            d = decisions.get(key)
            decided = None
            if d:
                decided = d
                if not d.get("none"):
                    to, endpoint = d.get("service") or to, d.get("endpoint") or endpoint
            relations.append({"key": key, "from": e["from"], "type": e.get("type", "http"), "method": c.get("method"),
                              "target": c.get("caller_target"), "path": c.get("caller_path"),
                              "original_to": e["to"], "original_endpoint": c.get("endpoint"),
                              "to": None if d and d.get("none") else to, "endpoint": endpoint,
                              "status": c.get("status"), "verification": c.get("verification"),
                              "reason": c.get("reason"), "evidence": c.get("evidence", []), "decided": decided})
            if d and d.get("none"):
                continue
            ek = (e["from"], to, e.get("type", "http"))
            edge = edges.setdefault(ek, {"id": f"{e['from']}->{to}:{e.get('type','http')}", "from": e["from"], "to": to,
                                         "type": e.get("type", "http"), "calls": []})
            v = ver_by_key.get(key, {})
            if e.get("type") == "queue":
                pub = next(iter(m for m in msgs.get(e["from"], []) if m.get("direction") == "publishes"), None)
                sub = next(iter(m for m in msgs.get(to, []) if m.get("direction") == "consumes"), None)
                payload = {"message_sent": (pub or {}).get("message"), "message_received": (sub or {}).get("message")}
            else:
                cp = find_call(e["from"], c.get("method"), c.get("caller_target"), c.get("caller_path")) or {}
                ep = find_ep(to, endpoint) or {}
                payload = {"sends": cp.get("sends"), "expects": cp.get("expects"),
                           "accepts": ep.get("accepts"), "returns": ep.get("returns")}
            edge["calls"].append({
                "key": key, "method": c.get("method"), "caller_target": c.get("caller_target"),
                "caller_path": c.get("caller_path"), "endpoint": endpoint, "status": c.get("status"),
                "verification": c.get("verification") or (v.get("scenario") if v else None),
                "scenario": v.get("scenario"), "name_fit": v.get("name_fit"),
                "checks": c.get("checks", []), "payload_check": c.get("payload_check"),
                "reason": c.get("reason"), "warning": c.get("warning"), "evidence": c.get("evidence", []),
                "caller_evidence": ev_of(e["from"], "calls", c.get("method"), c.get("caller_path")),
                "callee_evidence": ev_of(to, "serves", (endpoint or " ").split(" ")[0], (endpoint or " ").partition(" ")[2]),
                "decided": decided, "payload": payload,
            })
    for edge in edges.values():
        edge["status"] = max((c.get("status") or "candidate" for c in edge["calls"]), key=lambda s: rank.get(s, 0))
        if any(c.get("decided") for c in edge["calls"]): edge["status"] = "confirmed"
        edge["needs_review"] = any((c.get("verification") or "") in ("needs-human",) for c in edge["calls"])

    # ---- review items: skill 4's human_review entries still marked needs-human, plus graph calls marked needs-human
    review, seen = [], set()

    def add_review(key, scenario, question, caller, method, target, path, reason, evidence, opts):
        if key in seen: return
        seen.add(key)
        review.append({"key": key, "scenario": scenario or "needs a human", "question": question, "caller": caller,
                       "method": method, "target": target, "path": path, "reason": reason,
                       "evidence": [x if isinstance(x, dict) else {"page": str(x)} for x in (evidence or [])],
                       "options": opts[:4], "decided": decisions.get(key)})

    for i, x in enumerate(ver.get("human_review", [])):
        # a kept/corrected entry is settled unless it still asks a human a question (e.g. edge kept, hostname undecided)
        if (x.get("decision") or "needs-human") in ("kept", "corrected", "verified") and not x.get("question"): continue
        opts = []
        if x.get("callee"):
            opts.append({"service": x["callee"], "endpoint": x.get("endpoint"), "fit": x.get("name_fit"), "why": "current mapping (name/host/path)"})
        for o in (x.get("options") or x.get("alternatives") or []):
            if isinstance(o, dict) and o.get("service") and not any(p["service"] == o["service"] for p in opts):
                opts.append({"service": o["service"], "endpoint": o.get("endpoint"), "fit": o.get("fit"), "why": o.get("why") or "payload match"})
        if x.get("caller"):
            key = call_key(x.get("caller"), x.get("method"), x.get("target"), x.get("path"))
        else:
            key = f"review:{x.get('id') or i}"
        add_review(key, x.get("scenario"), x.get("item") or x.get("question"), x.get("caller"), x.get("method"),
                   x.get("target"), x.get("path"), x.get("reason"), x.get("evidence"), opts)
    for e in graph.get("edges", []):
        for c in e.get("calls", []):
            if c.get("verification") == "needs-human":
                key = call_key(e["from"], c.get("method"), c.get("caller_target"), c.get("caller_path"))
                opts = [{"service": e["to"], "endpoint": c.get("endpoint"), "fit": None, "why": "current mapping"}]
                for o in c.get("options", []) or []:
                    if isinstance(o, dict) and o.get("service") and o["service"] != e["to"]:
                        opts.append({"service": o["service"], "endpoint": o.get("endpoint"), "fit": o.get("fit"), "why": o.get("why", "")})
                add_review(key, c.get("scenario"), None, e["from"], c.get("method"), c.get("caller_target"),
                           c.get("caller_path"), c.get("reason"), c.get("evidence"), opts)

    # ---- nodes
    nodes = []
    for sid, s in services.items():
        nodes.append({"id": sid, "repo": s.get("repo"), "name": s.get("name"), "kind": s.get("kind"),
                      "language": s.get("language"), "framework": s.get("framework"),
                      "hostnames": s.get("hostnames", []), "ports": s.get("ports", []),
                      "serves": [{"method": x.get("method"), "path": x.get("path"), "summary": x.get("summary"),
                                  "evidence": x.get("evidence", []),
                                  "payload": {k: (find_ep(sid, f"{x.get('method','')} {x.get('path','')}") or {}).get(k) for k in ("accepts", "returns")}}
                                 for x in s.get("serves", [])],
                      "messaging": s.get("messaging", []), "infra": s.get("infra", []),
                      "evidence": s.get("evidence", []), "notes": s.get("notes", [])})
    known = {n["id"] for n in nodes}
    linked = {e["from"] for e in edges.values()} | {e["to"] for e in edges.values()}
    for n in graph.get("nodes", []):
        if n["id"] not in known and n["id"] in linked:   # external systems only when something calls them
            nodes.append({"id": n["id"], "repo": n.get("repo"), "name": n["id"].split("/")[-1], "kind": n.get("kind", "external"),
                          "hostnames": n.get("hostnames", []), "ports": [], "serves": [], "messaging": [], "infra": [], "evidence": [], "notes": []})

    # ---- relation states: confirmed (automatically) | needs_review | confirmed_by_you | changed (by you) | removed
    review_by_key = {r["key"]: r for r in review}
    for r in relations:
        d, ri = r["decided"], review_by_key.get(r["key"])
        r["options"] = (ri or {}).get("options") or []
        r["question_reason"] = (ri or {}).get("reason")
        if d:
            if d.get("none"): r["state"] = "removed"
            elif r["to"] != r["original_to"] or (r["endpoint"] or "") != (r["original_endpoint"] or ""): r["state"] = "changed"
            else: r["state"] = "confirmed_by_you"
        elif ri or r["verification"] == "needs-human" or rank.get(r["status"] or "", 0) < 3:
            r["state"] = "needs_review"
        else:
            r["state"] = "confirmed"
    rel_keys = {r["key"] for r in relations}
    questions = [r for r in review if r["key"] not in rel_keys]   # review items that are not one mapped call

    return {"nodes": nodes, "edges": list(edges.values()), "review": review, "relations": relations, "questions": questions,
            "flows": graph.get("flows", []),
            "summary": {"services": len(nodes), "edges": len(edges), "review": len(review), "relations": len(relations),
                        "review_open": sum(1 for r in relations if r["state"] == "needs_review")
                                       + sum(1 for q in questions if not q.get("decided"))}}
