#!/usr/bin/env python3
"""Copy a finished trace's workspace into demo/ws so "Demo data" mode can replay it.

usage: python scripts/make_demo.py <data_dir>/traces/<id>/ws
"""
import shutil, sys
from pathlib import Path

src = Path(sys.argv[1]).resolve()
dest = Path(__file__).resolve().parent.parent / "demo" / "ws"
if dest.exists(): shutil.rmtree(dest)
keep = ["service-inventory/services.json", "service-map"]
dest.mkdir(parents=True)
for d in src.iterdir():
    if (d / "openwiki").is_dir():
        shutil.copytree(d / "openwiki", dest / d.name / "openwiki", ignore=shutil.ignore_patterns(".claims", ".openwiki*", "*.log"))
shutil.copytree(src / "payloads", dest / "payloads", ignore=shutil.ignore_patterns("_notes"))
(dest / "service-inventory").mkdir()
shutil.copy(src / "service-inventory" / "services.json", dest / "service-inventory" / "services.json")
if (src / "service-inventory" / "services.md").exists():
    shutil.copy(src / "service-inventory" / "services.md", dest / "service-inventory" / "services.md")
shutil.copytree(src / "service-map", dest / "service-map", ignore=shutil.ignore_patterns("_notes"))
print("demo data written to", dest)
