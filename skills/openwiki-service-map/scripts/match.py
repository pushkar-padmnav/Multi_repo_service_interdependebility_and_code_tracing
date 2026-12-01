#!/usr/bin/env python3
"""Deterministic first pass of cross-repo service matching.

Reads the outputs of openwiki-service-inventory (services.json) and
openwiki-payload-samples (one or more payloads.json), and writes candidate
edges with the evidence for each check. The agent reviews these, resolves
what is left with the wikis, and writes the final graph.

usage: match.py <services.json> <payloads.json or folder> [...] [--aliases aliases.json] -o candidates.json
"""
import argparse, glob, json, math, os, re, sys
from collections import defaultdict
from urllib.parse import urlparse

# ---------- loading ----------
ap = argparse.ArgumentParser()
ap.add_argument("services")
ap.add_argument("payloads", nargs="*")
ap.add_argument("-o", "--out", default="service-map/_candidates.json")
ap.add_argument("--aliases", help="JSON list of {host, service, evidence} found in deployment files described by the wikis")
a = ap.parse_args()

inv = json.load(open(a.services))
services = {s["id"]: s for s in inv["services"]}
items = []
for p in a.payloads:
    files = [p] if p.endswith(".json") else glob.glob(os.path.join(p, "**", "payloads.json"), recursive=True)
    for f in files:
        items += json.load(open(f)).get("items", [])

# ---------- helpers ----------
def norm_path(p):
    if not p: return None
    p = p.split("?")[0].rstrip("/") or "/"
    return [("*" if re.fullmatch(r"\{[^}]*\}|:\w+|<[^>]*>|\*+", seg) else seg.lower()) for seg in p.strip("/").split("/")] if p != "/" else []

def path_match(call, served):
    """call/served are normalised segment lists. Returns 'exact', 'suffix' or None."""
    if call is None or served is None: return None
    def eq(x, y): return x == y or x == "*" or y == "*"
    def literal_hits(xs, ys): return sum(1 for x, y in zip(xs, ys) if x == y and x != "*")
    if len(call) == len(served) and all(eq(x, y) for x, y in zip(call, served)) and (literal_hits(call, served) or not call):
        return "exact"
    if served and len(call) == len(served) and all(y == "*" for y in served):
        return "generic"   # e.g. a catch-all route such as /{entity}/{id}
    # caller may include a base path the callee strips, or the reverse; needs a real (non-parameter) segment in common
    for big, small in ((call, served), (served, call)):
        if small and len(big) > len(small):
            tail = big[-len(small):]
            if all(eq(x, y) for x, y in zip(tail, small)) and literal_hits(tail, small): return "suffix"
    return None

HOST_RE = re.compile(r"^[a-z]+://([^/:\[\]{}$]+)", re.I)
def host_of(target):
    if not target: return None
    m = HOST_RE.match(target.strip())
    if m: return m.group(1).lower()
    t = target.strip().lower()
    if re.fullmatch(r"[a-z0-9][a-z0-9_.-]*", t) and t not in ("runtime", "unknown"): return t.split(".")[0]
    return None

def url_path(target):
    if not target or not re.match(r"[a-z]+://", target.strip(), re.I): return None
    try:
        u = urlparse(re.sub(r"\[[^\]]*\]|\$\{[^}]*\}", "", target))
        return u.path or None
    except Exception:
        return None

def field_paths(payload):
    if not payload or not payload.get("fields"): return set()
    out = set()
    for f in payload["fields"]:
        p = re.sub(r"\[\]", "", f["path"]).lower()
        p = re.sub(r"(^|\.)(_embedded|_links)\.[^.]+", r"\1\2", p)  # collapse HAL relation names
        out.add(p.strip("."))
    return out

def urls_in(obj):
    if isinstance(obj, str):
        if re.match(r"https?://", obj): yield obj
    elif isinstance(obj, dict):
        for v in obj.values(): yield from urls_in(v)
    elif isinstance(obj, list):
        for v in obj: yield from urls_in(v)

# ---------- indexes ----------
host_index = defaultdict(set)   # host -> {(service_id, how)}
for sid, s in services.items():
    for h in s.get("hostnames", []): host_index[h.lower()].add((sid, "hostname"))
    host_index[s["name"].lower()].add((sid, "service-name"))
if a.aliases and os.path.exists(a.aliases):
    for al in json.load(open(a.aliases)):
        if al.get("service") in services: host_index[al["host"].lower()].add((al["service"], "alias"))

served = defaultdict(list)       # service_id -> [item]
callers, publishers, consumers = [], [], []
for it in items:
    k = it["kind"]
    if k == "serves": served[it["service_id"]].append(it)
    elif k == "calls": callers.append(it)
    elif k == "messaging":
        (publishers if it.get("direction") == "publishes" else consumers).append(it)

# rarity: in how many services does each field path appear (receiver side)
df = defaultdict(set)
for sid, lst in served.items():
    for it in lst:
        for key in ("accepts", "returns"):
            for f in field_paths(it.get(key)): df[f].add(sid)
for it in consumers:
    for f in field_paths(it.get("message")): df[f].add(it["service_id"])
N = max(1, len(services))
def w(f): return math.log((N + 1) / (len(df.get(f, ())) + 0.5))

def fit(need, have):
    """Weighted share of `need` fields found in `have`. None if nothing to compare."""
    if not need or not have: return None
    tot = sum(w(f) for f in need)
    got = sum(w(f) for f in need & have)
    return round(got / tot, 2) if tot else None

# runtime URL hints: URLs that appear inside any sample payload body
url_hints = []
for it in items:
    for key in ("sends", "accepts", "returns", "expects", "message"):
        p = it.get(key)
        if p and p.get("body") is not None:
            for u in urls_in(p["body"]):
                url_hints.append({"url": u, "host": host_of(u), "path": norm_path(urlparse(u).path),
                                  "from": f"{it['service_id']} {it.get('method','')} {it.get('path','')} {key}"})

# ---------- match calls ----------
def score_endpoint(call, ep):
    cpath = norm_path(call.get("path") or url_path(call.get("target", "")))
    pm = path_match(cpath, norm_path(ep.get("path")))
    mm = (not call.get("method") or not ep.get("method") or call["method"].upper() == ep["method"].upper())
    sends = call.get("sends") or {}
    if sends.get("status") == "complete":
        req = fit(field_paths(ep.get("accepts")), field_paths(sends))   # does the caller supply what the callee reads?
    else:
        req = fit(field_paths(sends), field_paths(ep.get("accepts")))   # partial body: are the known fields ones the callee accepts?
    res = fit(field_paths(call.get("expects")), field_paths(ep.get("returns")))    # does the callee return what the caller reads?
    pay = [x for x in (req, res) if x is not None]
    pay = round(sum(pay) / len(pay), 2) if pay else None
    return {"endpoint": f"{ep.get('method','')} {ep.get('path','')}".strip(), "path": pm, "method_ok": mm,
            "request_fit": req, "response_fit": res, "payload_fit": pay}

def rank(call, sids):
    out = []
    for sid in sids:
        if sid == call["service_id"]: continue
        for ep in served.get(sid, []):
            sc = score_endpoint(call, ep)
            if not sc["method_ok"]: continue
            val = (2 if sc["path"] == "exact" else 1 if sc["path"] else 0) + (sc["payload_fit"] or 0)
            out.append((val, sid, sc))
    out.sort(key=lambda x: -x[0])
    return out

cands = []
for c in callers:
    host = host_of(c.get("target"))
    rec = {"caller": c["service_id"], "method": c.get("method"), "target": c.get("target"), "path": c.get("path"),
           "host": host, "host_match": [], "runtime_hints": [], "best": [], "status": None}
    sids = set()
    if host:
        for sid, how in host_index.get(host, ()):
            rec["host_match"].append({"service": sid, "how": how}); sids.add(sid)
    if not sids:
        # runtime or unknown host: look for URLs in other services' sample payloads with a matching path
        cp = norm_path(c.get("path"))
        for h in url_hints:
            if cp is not None and path_match(cp, h["path"]):
                rec["runtime_hints"].append(h)
                for sid, how in host_index.get(h["host"] or "", ()): sids.add(sid)
    ranked = rank(c, sids) if sids else rank(c, services.keys())
    rec["best"] = [{"service": sid, **sc} for _, sid, sc in ranked[:3]]
    top = ranked[0] if ranked else None
    by_host = bool(rec["host_match"])
    by_hint = bool(rec["runtime_hints"]) and bool(sids)
    if top is None:
        rec["status"] = "unresolved"
    else:
        pm, pf = top[2]["path"], top[2]["payload_fit"]
        located = by_host or by_hint
        payload_ok = pf is not None and pf >= 0.5
        if by_host and pm in ("exact", "suffix"): status = "proven"
        elif located and (pm or payload_ok): status = "likely"
        elif (pm in ("exact", "suffix") and payload_ok) or located: status = "candidate"
        elif payload_ok: status = "candidate"
        else: status = "unresolved"
        rec["status"] = status
        rec["resolved_to"] = top[1] if status != "unresolved" else None
        rec["endpoint"] = top[2]["endpoint"]
        rec["payload_fit"] = pf
        rec["payload_check"] = ("not comparable" if pf is None else "confirms" if pf >= 0.5 else
                                "weak" if pf >= 0.25 else "contradicts")
        rec["resolved_by"] = [n for n, ok in (("host", by_host), ("runtime-url-in-payload", by_hint),
                                              ("path:" + str(pm), pm is not None), ("payload", payload_ok)) if ok]
    cands.append(rec)

# ---------- match messaging ----------
msg = []
for p in publishers:
    for q in consumers:
        if p["service_id"] == q["service_id"]: continue
        same = (p.get("destination") or "").lower() == (q.get("destination") or "").lower()
        pf = fit(field_paths(q.get("message")), field_paths(p.get("message")))
        if same or (pf or 0) >= 0.8:
            msg.append({"publisher": p["service_id"], "consumer": q["service_id"], "destination": p.get("destination"),
                        "destination_match": same, "payload_fit": pf,
                        "status": "proven" if same and (pf or 0) >= 0.5 else "likely" if same else "candidate"})

unmatched_pub = [p["service_id"] + " " + str(p.get("destination")) for p in publishers
                 if not any(m["publisher"] == p["service_id"] and m["destination"] == p.get("destination") for m in msg)]

os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
json.dump({"calls": cands, "messaging": msg, "unmatched_publishers": unmatched_pub,
           "field_rarity": {f: len(s) for f, s in sorted(df.items(), key=lambda x: -len(x[1]))[:25]}},
          open(a.out, "w"), indent=1)

# short report
from collections import Counter
print("calls:", dict(Counter(c["status"] for c in cands)), "| messaging links:", len(msg))
pairs = defaultdict(list)
for c in cands:
    if c.get("resolved_to"): pairs[(c["caller"], c["resolved_to"])].append(c["status"])
for m in msg: pairs[(m["publisher"], m["consumer"])].append(m["status"] + "(queue)")
for (x, y), st in sorted(pairs.items()):
    print(f"  {x} -> {y}: {dict(Counter(st))}")
for c in cands:
    if c["status"] == "unresolved": print("  unresolved:", c["caller"], c["method"], c["target"], c["path"])
print("wrote", a.out)
