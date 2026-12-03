# MultiRepo Interdependency

Trace how services call each other across many repositories.
Add repos (zip uploads or GitHub links), press **Trace project**, and get:

- a **service view**: a top-down graph of which service calls which, with the sample
  JSON each call sends and receives, and every URL linking to the evidence behind it
  (the wiki page, or the exact code line in Graphify mode);
- a **needs confirmation** list for mappings the tools could not settle, where you pick
  the right service;
- a **repo view** to browse each repo's generated wiki (OpenWiki) or its knowledge graph,
  code graph and code (Graphify).

Pick the **Engine** on the Trace tab:

| Engine | What it builds per repo | Links point to |
|---|---|---|
| **OpenWiki** | A wiki written by an LLM, then the 4 skills read the wikis | Wiki pages |
| **Graphify** | No wiki. A code graph from [Graphify](https://github.com/Graphify-Labs/graphify) (tree-sitter, no LLM), then an LLM walk writes routes, outgoing calls, queues and hostnames into a knowledge graph on top of it | Code at `file:line` |

Both engines write the same result files, so the service view, review list and
"Download for LLM" work the same way for both.

Everything runs in Docker. All model work goes through **LangChain Deep Agents** with your
own API key (Claude by default), and every run can be traced in **LangSmith**.

## How a trace works (OpenWiki engine)

| Step | What runs | Output |
|---|---|---|
| 1 | Fetch: `git clone` GitHub links, or use the uploaded zips | `/data/projects/<id>/repos/<repo>` |
| 2 | [OpenWiki](https://github.com/langchain-ai/openwiki) on every repo, separately (`PARALLEL_REPOS` at once). This is OpenWiki's own engine, which is built on Deep Agents: `openwiki --init -p` with our provider, model and key | `<repo>/openwiki/` |
| 3 | Build a workspace with all wikis + the 4 skills | `/data/traces/<id>/ws` |
| 4 | Skill 1 `openwiki-service-inventory`: services, hostnames, endpoints, outbound calls, queues | `service-inventory/services.json` |
| 5 | Skill 2 `openwiki-payload-samples`: sample request/response JSON, one isolated run per repo | `payloads/<repo>/payloads.json` |
| 6 | Skill 3 `openwiki-service-map`: match calls to services across repos | `service-map/graph.json` |
| 7 | Skill 4 `openwiki-map-verify`: check the map against the payloads, list what needs a human | `service-map/verification.json` |
| 8 | Save everything to Postgres | `trace_results` table |

**Skills 1 to 4** each run as one Deep Agents agent (`backend/app/agent.py`):

- `create_deep_agent(model=..., skills=["/skills/"], backend=FilesystemBackend(root_dir=<workspace>, virtual_mode=True))`.
  The agent sees only that step's workspace and loads the skills from `skills/` the
  Deep Agents way (progressive disclosure of each `SKILL.md`).
- There is **no shell**. The agent gets one extra tool, `run_skill_script`, which can only
  run the Python scripts shipped inside the skills (`match.py`, `verify.py`,
  `compare_payloads.py`), inside the workspace.

"Reuse existing wikis" skips step 2 for repos that already have an `openwiki/` folder.
Every account starts with a **Sock Shop demo (8 repos)** project: the original
[Sock Shop](https://github.com/microservices-demo) repos with their GitHub links, their code (bundled unchanged
in `demo/src/`, so no network is needed), their OpenWiki wikis and a finished trace (stored in `demo/ws/`),
loaded with no model calls. It can be traced again for real like any other project.
**Demo data** mode replays that stored result in any project.

## How a trace works (Graphify engine)

The code itself is turned into a graph without a model; the LLM only adds what a code graph
cannot hold (URL strings, route paths, queue names), so it reads far less than a full wiki.

| Step | What runs | LLM? | Output |
|---|---|---|---|
| 1 | Fetch, the same as OpenWiki | no | `/data/projects/<id>/repos/<repo>` |
| 2 | Code graph: `graphify extract <repo> --code-only` (functions, classes, files and the calls/imports between them) plus an HTML picture of it | no | `<repo>/graphify-out/graph.json`, `graph.html` |
| 3 | Skill `graphify-seeds`: starting points (route annotations, HTTP clients, queue clients, Express/mux/amqp files) and hostnames/ports from docker-compose, k8s and Dockerfiles | no | `seeds/<repo>.json` |
| 4 | Skill `graphify-walk`, one run per repo: walks the graph from each seed and writes routes, outgoing calls (`calls_host`, path, where the URL comes from), queues and the service's hostnames into the knowledge graph | yes | `<repo>/kg/overlay.json` |
| 5 | Skill `graphify-service-inventory`: a script turns the knowledge graphs into the service list; the LLM only covers seeds the walk missed | script | `service-inventory/services.json` |
| 6 | Skill `graphify-payload-samples`, one run per repo | yes | `payloads/<repo>/payloads.json` |
| 7 | Skill `graphify-service-map`: scripts match calls to services (hostnames, queues, URLs passed in request bodies); the LLM settles the leftovers | scripts + LLM | `service-map/graph.json` |
| 8 | Skill `graphify-map-verify`: the same edge-case checks as OpenWiki's skill 4 | script + LLM | `service-map/verification.json` |
| 9 | Save to Postgres | no | `trace_results` table |

Example: in `orders`, the walk starts at the `POST /orders` handler, follows the graph into
the service that posts the payment, and records
`call: POST http://payment/paymentAuth (calls_host=payment)`. Step 7 then matches the host
`payment` to the `payment` repo, whose walk recorded the route `POST /paymentAuth`.

The knowledge graph is a separate overlay file: Graphify's own `graph.json` is never edited,
and every node keeps its `file:line` evidence. The agents get two extra tools, `gw` (read the
graph and the code) and `kg` (write the knowledge graph), plus `run_skill_script`; there is
still no shell. A second built-in project, **Sock Shop demo, Graphify (8 repos)**, holds a
finished Graphify trace of the same repos (stored in `demo/graphify-ws/`): all 9 links,
7 proven and 2 likely. The code-graph picture uses vis-network, bundled in
`backend/app/static/`, so it works offline.

## Containers

| Service | What it does |
|---|---|
| `db` | Postgres 16. Users (bcrypt password hashes), projects, repos, traces, results, decisions. Data in the `pgdata` volume. |
| `app` | FastAPI API + the built React UI on port 8000. Queues traces. |
| `worker` | Runs queued traces: git, Node + OpenWiki, Graphify, Python + Deep Agents. Repos, wikis and workspaces in the `appdata` volume. |

Both volumes survive `docker compose restart`, `down`/`up`, image rebuilds and reboots.
Only `docker compose down -v` (or deleting the volumes) erases them.

## Run it

You only need **Docker** (Docker Desktop on Windows/macOS).

```bash
cp .env.example .env     # Windows: copy .env.example .env
# edit .env: SECRET_KEY, ADMIN_PASSWORD, ANTHROPIC_API_KEY, optionally LANGSMITH_API_KEY
docker compose up -d --build
Also add the ANTHROPIC_API_KEY in UI under settings
```

or `.\start.ps1` (Windows) / `./start.sh` (macOS, Linux). Open http://localhost:8000 and
sign in with `ADMIN_USER` / `ADMIN_PASSWORD`, or create an account. Every new account gets
a default project called "My Project". The Trace tab shows which model will be used and
whether LangSmith tracing is on.

Useful commands:

```bash
docker compose logs -f worker          # watch a trace run
docker compose restart worker          # after changing .env
docker compose up -d --build           # after changing code
docker compose exec db pg_dump -U mri mri > backup.sql    # back up the database
```

Deploying to a server: see [deploy/EC2.md](deploy/EC2.md).

## Model and keys (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | `anthropic` | `anthropic`, `openai`, `gemini`, `openrouter`, `bedrock`, `mistral` or `openai-compatible`. Used for both OpenWiki and the skills. |
| `LLM_MODEL` | `claude-sonnet-5-5` | Model id for that provider |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` / `OPENROUTER_API_KEY` | | Key for the chosen provider |
| `LANGSMITH_API_KEY` | empty | Set it to turn on LangSmith tracing |
| `LANGSMITH_PROJECT` | `multirepo-interdependency` | LangSmith project the runs go to |
| `PARALLEL_REPOS` | `2` | Repos handled at once in the OpenWiki and payload steps |
| `OPENWIKI_PAGE_CONCURRENCY` | `2` | Wiki pages written at once per repo |
| `LLM_RECURSION_LIMIT` | `1000` | Max agent steps per skill run |
| `STEP_TIMEOUT_SEC` | `3600` | Time limit for one OpenWiki run |
| `SECRET_KEY` | | Signs session cookies. Set a long random value. |
| `ADMIN_USER`, `ADMIN_PASSWORD` | | First user, created at startup |
| `ALLOW_SIGNUP` | `true` | Show "Create an account" on the login page |
| `COOKIE_SECURE` | `false` | Set `true` when served over HTTPS |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | `mri` | Database inside Docker |

### What you see in LangSmith

With `LANGSMITH_API_KEY` set, each trace produces:

- one run per skill step, named `trace <id> · skill1-inventory` (and so on; in Graphify
  mode `walk-<repo>`, `payloads-<repo>`, `map`, `verify`), tagged `trace-<id>`, with
  every model call and tool call inside it;
- OpenWiki's own runs per repo (its planner and each page worker), grouped in a LangSmith
  thread named `mri-trace-<id>-<repo>`.

Filter by the tag `trace-<id>` to see one whole trace.

## Layout

```
backend/app/        FastAPI app: auth, projects, repos, results, wiki reader
backend/app/pipeline.py   The trace steps (OpenWiki engine)
backend/app/pipeline_graphify.py   The trace steps (Graphify engine)
backend/app/graphify/     Graph tools: seeds, code reader, knowledge-graph writes (gw / kg)
backend/app/static/       vis-network for the code-graph picture (offline)
backend/app/agent.py      Deep Agents runner for the skills
backend/app/worker.py     Trace worker (the `worker` container)
frontend/src/       React UI: login, projects, sources, trace, service view, review, repo view
skills/             The skills (SKILL.md + scripts), loaded by Deep Agents:
                    openwiki-* (4) for the OpenWiki engine, graphify-* (6) for Graphify
demo/src/           Sock Shop source code (8 repos, without binaries); see demo/src/SOURCES.md
demo/ws/            Stored OpenWiki wikis and results of a trace of demo/src (the built-in demo)
demo/graphify-ws/   Stored code graphs, knowledge graphs and results of a Graphify trace of demo/src
deploy/EC2.md       Server deployment guide
```

## Notes

- If the provider refuses a run (wrong key, no credit, rate limit), the trace stops with
  that message. Fix `.env`, run `docker compose restart worker`, and trace again; wikis
  already generated are reused.
- Upload each repo as one `.zip`. A zip from GitHub's "Download ZIP" works as is.
- Only public GitHub links are cloned (`https://github.com/<owner>/<repo>`). For private
  repos, download them and upload the zip.
