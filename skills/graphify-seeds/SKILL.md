---
name: graphify-seeds
description: Step 1 of the Graphify mode. Picks the starting points for the graph walk from each repo's Graphify graph (route handlers, HTTP/queue client code, files that import web or messaging libraries) and lists the repo's deployment facts (compose services, k8s Services, Dockerfile ports). Deterministic, no LLM.
---

# Graphify seeds (no LLM)

Run `python3 scripts/seeds.py` with `MRI_WS` (workspace) and `MRI_SRC` (source root) set.
It writes `seeds/<repo>.json` for every repo that has `<repo>/graphify-out/graph.json`:

- `seeds`: graph nodes to start from, each with `why`:
  - `route-annotation:...` a method carrying `@RequestMapping`, `@GetMapping`, `@RabbitListener` and similar
  - `network-client-call:...` a method with an unresolved call on `RestTemplate`, `RabbitTemplate`, `WebClient`, ...
  - `imports ...` a file that imports a web, HTTP-client or messaging library but has no signal on a method
    (`whole_file: true` when Graphify extracted no functions from it, e.g. Express routes written as anonymous functions)
- `deployment`: compose services (`hostname`, `image`, `ports`, `self` = this repo's own service), k8s Services
  and Dockerfile `EXPOSE` ports, each with file and line.

Tests are skipped. The walk (step 2) must give every seed a verdict.
