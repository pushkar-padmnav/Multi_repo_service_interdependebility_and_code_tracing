#!/usr/bin/env python3
"""Deterministic aliases from deployment facts found in ANY repo (step 1 seeds):
a compose service in repo A whose image is built from repo B (image name == B, or == a service name of B)
gives B the alias <compose hostname>, with evidence. usage: aliases.py [-o service-map/_aliases.json]"""
import argparse, glob, json, os
ap = argparse.ArgumentParser(); ap.add_argument("-o", "--out", default="service-map/_aliases.json"); a = ap.parse_args()
inv = json.load(open("service-inventory/services.json"))
by_name = {}
for s in inv["services"]:
    by_name.setdefault(s["repo"], s["id"]); by_name.setdefault(s["name"], s["id"])
out, seen = [], set()
for f in sorted(glob.glob("seeds/*.json")):
    d = json.load(open(f))
    for x in d.get("deployment", []):
        if x.get("kind") != "compose-service" or not x.get("image"): continue
        img = x["image"].split(":")[0].split("/")[-1]
        sid = by_name.get(img)
        if not sid: continue
        have = next(s for s in inv["services"] if s["id"] == sid)["hostnames"]
        h = x.get("hostname")
        if h and h not in have and (h, sid) not in seen:
            seen.add((h, sid))
            out.append({"host": h, "service": sid, "evidence": f"{d['repo']}: {x['file']}:{x['line']} compose service '{x['service']}' runs image {x['image']}"})
os.makedirs(os.path.dirname(a.out), exist_ok=True)
json.dump(out, open(a.out, "w"), indent=1)
print(f"{len(out)} aliases: " + ", ".join(f"{x['host']}->{x['service']}" for x in out))
