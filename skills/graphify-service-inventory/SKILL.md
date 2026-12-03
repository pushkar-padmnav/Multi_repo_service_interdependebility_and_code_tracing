---
name: graphify-service-inventory
description: Step 3 of the Graphify mode. Builds service-inventory/services.json (same schema as the OpenWiki path) from the routes, calls, queues and hostnames that the graph walk wrote into each repo's knowledge graph, and checks that every seed was walked. Use after graphify-walk.
---

# Graphify service inventory

1. Run the script (no LLM): `skill-script graphify-service-inventory kg_inventory.py`
   (Deep Agents: `run_skill_script("graphify-service-inventory", "kg_inventory.py", [])`).
   It writes `service-inventory/services.json`, `services.md` and `coverage.json`.
2. Read `service-inventory/coverage.json`. If every seed has a verdict, you are done.
3. Only for seeds listed under `missing`: walk them with the graphify-walk skill's method
   (`gw -r <repo> code <seed>`, follow edges, `kg -r <repo> route|call|queue ...`, `kg -r <repo> seed-done ...`),
   then run the script again.
4. Report the script's last line.

Rules: a hostname comes only from the repo's own deployment facts (see graphify-walk). Never copy a repo folder
name into hostnames. Evidence for every entry is a code line (`file#Ln`), which the UI opens directly.
