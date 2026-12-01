#!/usr/bin/env python3
"""Cross-check a service map (skill 3) against payload samples (skill 2).

For every mapped call it asks: does the payload agree with the service the
name/host/path picked? If not, which service does the payload point to, is
there a crossed pair (swap), or is it undecidable? It also looks for payload
homes for calls the map left unresolved.

usage: verify.py <graph.json | _candidates.json> <payloads.json or folder> [...]
                 [-o service-map/verification.json]
"""
import argparse, glob, json, math, os, re
from collections import defaultdict

ap = argparse.ArgumentParser()
ap.add_argument("map")
ap.add_argument("payloads", nargs="+")
ap.add_argument("-o", "--out", default="service-map/verification.json")
ap.add_argument("--confirm", type=float, default=0.6)
ap.add_argument("--contradict", type=float, default=0.25)
ap.add_argument("--margin", type=float, default=0.15, help="how much better an alternative must fit")
ap.add_argument("--decisive", type=float, default=1.5, help="minimum total rarity weight for a payload verdict")
a = ap.parse_args()

# ---------- load ----------
items = []
for p in a.payloads:
    files = [p] if p.endswith(".json") else glob.glob(os.path.join(p, "**", "payloads.json"), recursive=True)
    for f in files: items += json.load(open(f)).get("items", [])
serves = [i for i in items if i["kind"] == "serves"]
calls_p = [i for i in items if i["kind"] == "calls"]
pubs = [i for i in items if i["kind"] == "messaging" and i.get("direction") == "publishes"]
subs = [i for i in items if i["kind"] == "messaging" and i.get("direction") == "consumes"]
services = sorted({i["service_id"] for i in items})

m = json.load(open(a.map))
mapped = []  # (caller, callee, method, caller_path, caller_target, endpoint, status, type)
if "edges" in m:
    for e in m["edges"]:
        for c in e["calls"]:
            mapped.append(dict(caller=e["from"], callee=e["to"], type=e["type"], method=c.get("method"),
                               path=c.get("caller_path"), target=c.get("caller_target"),
                               endpoint=c.get("endpoint"), status=c.get("status")))
    unresolved = []
else:  # _candidates.json from match.py
    for c in m["calls"]:
        if c.get("resolved_to"):
            mapped.append(dict(caller=c["caller"], callee=c["resolved_to"], type="http", method=c.get("method"),
                               path=c.get("path"), target=c.get("target"), endpoint=c.get("endpoint"), status=c["status"]))
    for q in m.get("messaging", []):
        mapped.append(dict(caller=q["publisher"], callee=q["consumer"], type="queue", method="publish",
                           path=None, target=q.get("destination"), endpoint="queue " + str(q.get("destination")), status=q["status"]))
    unresolved = [c for c in m["calls"] if not c.get("resolved_to")]

# ---------- field helpers (same rules as openwiki-service-map/match.py) ----------
def fields(p):
    if not p or not p.get("fields"): return set()
    out = set()
    for f in p["fields"]:
        x = re.sub(r"\[\]", "", f["path"]).lower()
        x = re.sub(r"(^|\.)(_embedded|_links)\.[^.]+", r"\1\2", x)
        out.add(x.strip("."))
    return out

df = defaultdict(set)
for i in serves:
    for k in ("accepts", "returns"):
        for f in fields(i.get(k)): df[f].add(i["service_id"])
for i in subs:
    for f in fields(i.get("message")): df[f].add(i["service_id"])
N = max(1, len(services))
def w(f): return math.log((N + 1) / (len(df.get(f, ())) + 0.5))

def fit(need, have):
    if not need or not have: return None, 0.0
    tot = sum(w(f) for f in need)
    return (round(sum(w(f) for f in need & have) / tot, 2) if tot else None), tot

def call_fit(c, ep):
    """Returns (fit, weight) for a caller payload item against a served endpoint item."""
    # request side: receivers often ignore extra fields, and sender bodies are often partial,
    # so take the better of "sender covers what receiver reads" and "known sender fields are accepted"
    s = c.get("sends") or {}
    a1 = fit(fields(ep.get("accepts")), fields(s)); a2 = fit(fields(s), fields(ep.get("accepts")))
    rq, wq = max((x for x in (a1, a2) if x[0] is not None), key=lambda x: x[0], default=(None, 0.0))
    rs, ws = fit(fields(c.get("expects")), fields(ep.get("returns")))
    vals = [(v, wt) for v, wt in ((rq, wq), (rs, ws)) if v is not None]
    if not vals: return None, 0.0
    tw = sum(wt for _, wt in vals)
    return round(sum(v * wt for v, wt in vals) / tw, 2) if tw else None, round(tw, 2)

def norm(p): return re.sub(r"\{[^}]*\}", "{}", (p or "").split("?")[0].rstrip("/").lower())

def find_call(r):
    hits = [c for c in calls_p if c["service_id"] == r["caller"]
            and (c.get("method") or "").upper() == (r["method"] or "").upper() and norm(c.get("path")) == norm(r["path"])]
    exact = [c for c in hits if r.get("target") and c.get("target") == r["target"]]
    return (exact or hits or [None])[0]

def find_ep(sid, endpoint):
    if not endpoint: return None
    meth, _, path = endpoint.partition(" ")
    for e in serves:
        if e["service_id"] == sid and (e.get("method") or "").upper() == meth.upper() and norm(e.get("path")) == norm(path):
            return e
    return None

def ranking(c):
    out = []
    for e in serves:
        if e["service_id"] == c["service_id"]: continue
        if c.get("method") and e.get("method") and c["method"].upper() != e["method"].upper(): continue
        f, wt = call_fit(c, e)
        if f is not None: out.append({"service": e["service_id"], "endpoint": f"{e.get('method','')} {e.get('path','')}", "fit": f, "weight": wt})
    out.sort(key=lambda x: (-(x["weight"] >= a.decisive), -x["fit"], -x["weight"]))
    # best per service
    seen, best = set(), []
    for x in out:
        if x["service"] in seen: continue
        seen.add(x["service"]); best.append(x)
    return best

# ---------- verdict per mapped call ----------
results = []
for r in mapped:
    rec = {**r}
    if r["type"] == "queue":
        p = next((x for x in pubs if x["service_id"] == r["caller"]), None)
        q = next((x for x in subs if x["service_id"] == r["callee"]), None)
        f, wt = fit(fields(q and q.get("message")), fields(p and p.get("message")))
        rec.update(name_fit=f, weight=round(wt, 2))
        alts = []
        for s in subs:
            if p and s["service_id"] not in (r["caller"], r["callee"]):
                fs, ws = fit(fields(s.get("message")), fields(p.get("message")))
                if fs is not None and fs >= a.confirm: alts.append({"service": s["service_id"], "endpoint": "queue " + str(s.get("destination")), "fit": fs})
        rec["alternatives"] = alts
        if f is None: rec["scenario"] = "S2 name-only"
        elif f >= a.confirm: rec["scenario"] = "S1 aligned"
        elif f >= a.contradict: rec["scenario"] = "S11 queue message drift"
        else: rec["scenario"] = "S11 queue message mismatch"
        results.append(rec); continue

    c = find_call(r); ep = find_ep(r["callee"], r["endpoint"])
    if c is None:
        rec.update(scenario="S0 no payload record", name_fit=None); results.append(rec); continue
    f, wt = call_fit(c, ep) if ep else (None, 0.0)
    rank = ranking(c)
    best = rank[0] if rank else None
    second = rank[1] if len(rank) > 1 else None
    rec.update(name_fit=f, weight=wt, best=best, alternatives=[x for x in rank[:3] if x["service"] != r["callee"]])
    decisive = wt >= a.decisive
    if f is None:
        rec["scenario"] = "S2 name-only (no payload to compare)"
    elif not decisive and (best is None or best["weight"] < a.decisive):
        rec["scenario"] = "S13 payload not decisive (only common fields)"
    elif f >= a.confirm and (best is None or best["service"] == r["callee"] or best["fit"] - f < a.margin):
        rec["scenario"] = "S1 aligned"
    elif best and best["service"] != r["callee"] and best["fit"] >= a.confirm and best["fit"] - (f or 0) >= a.margin:
        rec["scenario"] = "S4 name says one service, payload says another"
    elif f < a.contradict:
        rec["scenario"] = "S3b payload contradicts, no better home"
    else:
        rec["scenario"] = "S3 payload weak"
    if best and second and best["service"] != second["service"] and best["fit"] >= 0.5 and best["fit"] - second["fit"] < 0.1 \
       and second["weight"] >= a.decisive \
       and rec["scenario"].startswith(("S4", "S3")):
        rec["scenario"] = "S7 ambiguous: several services fit equally"
    # S7 also covers matches the map made on payload alone: a lookalike that fits as well means a human must pick
    if r.get("status") == "candidate" and f is not None and f >= 0.5:
        ties = [x for x in rank if x["service"] != r["callee"] and x["weight"] >= a.decisive and x["fit"] >= f - 0.1 and x["fit"] >= 0.5]
        if ties:
            rec["scenario"] = "S7 ambiguous: several services fit equally"
            rec["alternatives"] = [{"service": r["callee"], "endpoint": r["endpoint"], "fit": f, "weight": wt}] + ties[:3]
    results.append(rec)

# ---------- S5: crossed pairs (swap) ----------
s4 = [x for x in results if x["scenario"].startswith("S4")]
swaps = []
for i, x in enumerate(s4):
    for y in s4[i + 1:]:
        if x["best"]["service"] == y["callee"] and y["best"]["service"] == x["callee"]:
            swaps.append({"services": sorted([x["callee"], y["callee"]]),
                          "evidence": [f"{x['caller']} {x['method']} {x['target']} {x['path']} -> mapped {x['callee']}, payload fits {x['best']['service']} ({x['name_fit']} vs {x['best']['fit']})",
                                       f"{y['caller']} {y['method']} {y['target']} {y['path']} -> mapped {y['callee']}, payload fits {y['best']['service']} ({y['name_fit']} vs {y['best']['fit']})"]})
            x["scenario"] = y["scenario"] = "S5 crossed pair: names likely swapped"
# hostname-level: every call to service X fits Y better and vice versa
by_target = defaultdict(list)
for x in results:
    if x.get("best"): by_target[x["callee"]].append(x)

# ---------- S6/S8: unresolved calls ----------
extra = []
for u in unresolved:
    c = find_call({"caller": u["caller"], "method": u.get("method"), "path": u.get("path"), "target": u.get("target")})
    rank = ranking(c) if c else []
    good = [x for x in rank if x["fit"] >= 0.5 and x["weight"] >= a.decisive]
    if not good: sc = "S8 orphan call: nothing fits (external or undocumented service)"
    elif len(good) == 1 or good[0]["fit"] - good[1]["fit"] >= 0.1: sc = "S6 payload-only match"
    else: sc = "S7 ambiguous: several services fit equally"
    named = sorted({h["service"] for h in u.get("host_match", [])})
    if named and good and good[0]["service"] not in named and sc.startswith("S6"):
        sc = "S4 name says one service, payload says another"
    extra.append({"caller": u["caller"], "method": u.get("method"), "target": u.get("target"), "path": u.get("path"),
                  "name_points_to": named, "scenario": sc, "options": rank[:3]})

# ---------- S9: endpoints nobody calls / S12 queues with same message, different name ----------
called = {(x["callee"], norm((x.get("endpoint") or " ").split(" ", 1)[-1])) for x in results}
orphans = [f"{e['service_id']} {e.get('method','')} {e.get('path','')}" for e in serves
           if (e["service_id"], norm(e.get("path"))) not in called and (fields(e.get("accepts")) or fields(e.get("returns")))]
queue_renames = []
for p in pubs:
    for s in subs:
        if p["service_id"] != s["service_id"] and (p.get("destination") or "").lower() != (s.get("destination") or "").lower():
            f, wt = fit(fields(s.get("message")), fields(p.get("message")))
            if f is not None and f >= 0.9 and wt >= a.decisive:
                queue_renames.append(f"{p['service_id']} publishes '{p.get('destination')}' and {s['service_id']} consumes '{s.get('destination')}' with the same message shape ({f}). Check exchange bindings or a renamed queue.")

review = [x for x in results + extra if x["scenario"][:2] in ("S4", "S5", "S7", "S6", "S8") or x["scenario"].startswith("S3b") or "mismatch" in x["scenario"]]
os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
json.dump({"mapped": results, "unresolved": extra, "swaps": swaps, "uncalled_endpoints": orphans,
           "queue_name_mismatches": queue_renames, "human_review": review}, open(a.out, "w"), indent=1)

from collections import Counter
print("mapped calls by scenario:", dict(Counter(x["scenario"] for x in results)))
if extra: print("unresolved calls:", dict(Counter(x["scenario"] for x in extra)))
for s in swaps: print("SWAP suspected:", s["services"]); [print("   ", e) for e in s["evidence"]]
for x in results:
    if x["scenario"][:2] in ("S4", "S7") or x["scenario"].startswith("S3b"):
        print(f"  {x['scenario']}: {x['caller']} {x['method']} {x['path']} -> {x['callee']} (fit {x['name_fit']}); options:",
              [(o['service'], o['endpoint'], o['fit']) for o in x.get('alternatives', [])[:2]])
for q in queue_renames: print("  ", q)
print("human review items:", len(review), "| wrote", a.out)
