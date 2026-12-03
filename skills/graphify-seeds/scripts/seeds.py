"""Step 1 (no LLM): write seeds/<repo>.json for every repo in the workspace."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mri_graph as M
out = M.WS / "seeds"; out.mkdir(exist_ok=True)
for r in M.repos():
    d = M.compute_seeds(r)
    (out / f"{r}.json").write_text(json.dumps(d, indent=1))
    print(f"{r}: {len(d['seeds'])} seeds, {len(d['deployment'])} deployment facts, self hostnames: "
          f"{sorted({x.get('hostname') for x in d['deployment'] if x.get('self') and x.get('hostname')})}")
