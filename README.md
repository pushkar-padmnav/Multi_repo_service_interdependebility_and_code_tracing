# MultiRepo Interdependency

Trace how services call each other across many repositories.
Add repos (zip uploads or GitHub links), press **Trace project**, and get:

- a **service view**: a top-down graph of which service calls which, with the sample
  JSON each call sends and receives, and every URL linking to the wiki page behind it;
- a **needs confirmation** list for mappings the tools could not settle, where you pick
  the right service;
- a **repo view** to browse each repo's generated wiki.

Everything runs in Docker. All model work goes through **LangChain Deep Agents** with your
own API key (Claude by default), and every run can be traced in **LangSmith**.

## How a trace works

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

**Skills 1 tclo 4** each run as one Deep Agents agent (`backend/app/agent.py`):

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

## Containers

| Service | What it does |
|---|---|
| `db` | Postgres 16. Users (bcrypt password hashes), projects, repos, traces, results, decisions. Data in the `pgdata` volume. |
| `app` | FastAPI API + the built React UI on port 8000. Queues traces. |
| `worker` | Runs queued traces: git, Node + OpenWiki, Python + Deep Agents. Repos, wikis and workspaces in the `appdata` volume. |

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

- one run per skill step, named `trace <id> · skill1-inventory` (and so on), tagged
  `trace-<id>`, with every model call and tool call inside it;
- OpenWiki's own runs per repo (its planner and each page worker), grouped in a LangSmith
  thread named `mri-trace-<id>-<repo>`.

Filter by the tag `trace-<id>` to see one whole trace.

## Layout

```
backend/app/        FastAPI app: auth, projects, repos, results, wiki reader
backend/app/pipeline.py   The trace steps
backend/app/agent.py      Deep Agents runner for the skills
backend/app/worker.py     Trace worker (the `worker` container)
frontend/src/       React UI: login, projects, sources, trace, service view, review, repo view
skills/             The 4 skills (SKILL.md + scripts), loaded by Deep Agents
demo/src/           Sock Shop source code (8 repos, without binaries); see demo/src/SOURCES.md
demo/ws/            Stored OpenWiki wikis and results of a trace of demo/src (the built-in demo)
deploy/EC2.md       Server deployment guide
```

## Notes

- If the provider refuses a run (wrong key, no credit, rate limit), the trace stops with
  that message. Fix `.env`, run `docker compose restart worker`, and trace again; wikis
  already generated are reused.
- Upload each repo as one `.zip`. A zip from GitHub's "Download ZIP" works as is.
- Only public GitHub links are cloned (`https://github.com/<owner>/<repo>`). For private
  repos, download them and upload the zip.
