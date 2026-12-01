---
type: testing
title: Testing Strategy
description: How the catalogue is tested — Go unit tests of the service layer with go-sqlmock, a Dockerised Python harness, container integration tests, and Dredd API contract tests seeded by hooks.js — and how to run each locally and in CI.
tags: [testing, go-test, sqlmock, dredd, docker, ci]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:32:57.290Z
sources:
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-582b7d514f988de607620090
    resource: repo://service_test.go
  - id: openwiki-source-6a3773a6831b1c3d005f24fa
    resource: repo://test/container.py
  - id: openwiki-source-1b85da12fdbe40dbfd2c2804
    resource: repo://test/Dockerfile
  - id: openwiki-source-fc9a7636d2bb0d1810b13cf4
    resource: repo://test/test.sh
  - id: openwiki-source-4e0e1bd1a9776842b23f2e9c
    resource: repo://test/unit.py
  - id: openwiki-source-e3ecbf5943d51162691b18d1
    resource: repo://test/util/Dredd.py
generated: { by: "claude-code", at: "2026-12-01T12:32:57.290Z" }
---

# Testing Strategy

Testing happens at three levels, all orchestrated through Docker:

| Level | Where | What it exercises |
| --- | --- | --- |
| Unit | `service_test.go` | `catalogueService` methods and `cut` against a mocked SQL driver |
| Container integration | `test/container.py` | Real `catalogue` + `catalogue-db` containers over HTTP |
| API contract | `test/container.py` → Dredd | Live responses vs. `api-spec/catalogue.json` |

There are no tests for `transport.go`, `endpoints.go`, `logging.go`, or
`main.go`; HTTP behavior is covered only by the container and Dredd tests.

## Go unit tests (`service_test.go`)

The tests construct the real service with `NewCatalogueService` over a
`go-sqlmock` connection wrapped by `sqlx.NewDb(db, "sqlmock")`. Five fixture
socks (`s1`–`s5`) with `odd`/`even`/`prime` tags are fed back as mocked rows.

- **`TestCatalogueServiceList`** — queues three `SELECT` results and checks
  paging (`pageNum`/`pageSize`) and row mapping (`ImageURL` built from two
  columns, `Tags` split from `tag_name`). The mock regex `"SELECT *"` matches any
  select and returns whatever rows were queued, so these tests verify mapping
  and pagination, **not** the SQL's filtering or ordering. For example, the
  `order: "tag"` case passes only because the mock returns rows pre-ordered.
- **`TestCatalogueServiceCount`** — expects a prepare + query and checks the
  scanned count.
- **`TestCatalogueServiceGet`** — an empty result must yield `ErrNotFound`; a
  single row must map to the full `Sock`.
- **`TestCatalogueServiceTags`** — expects `SELECT name FROM tag` and checks the
  returned names.
- **`TestCut`** — a table test of the pure pagination helper: zero page or size
  returns empty; windows are 1-indexed; out-of-range pages return empty; the
  last page is truncated.

Because SQL text is barely asserted, changes to query semantics (filters,
joins, `GROUP_CONCAT`) need container/contract tests or manual checks against
MySQL. See [Catalogue Database and Query Behavior](../data/catalogue-database.md).

To run directly (requires a GOPATH checkout at
`$GOPATH/src/github.com/microservices-demo/catalogue` and `gvt restore`):

```sh
go test -v -covermode=count -coverprofile=coverage.out
```

## The Docker test harness

`test/test.sh <script> [args]` builds (once) a `test-container` image from
`test/Dockerfile` — Python 3.6 Alpine with a Docker 1.8.3 client and
`requests` — and runs the named Python script inside it with the host Docker
socket mounted, the repository mounted at its host path, and `GOPATH` set to
`$PWD/vendor`. Tests therefore launch sibling containers on the host daemon.

`test/util/` holds small helpers:

- `Docker.py` — shells out to the `docker` CLI (`run`, `rm -f`, `inspect` for
  the container IP), raising on non-zero exit, and generates random container
  names.
- `Api.py` — `noResponse(url)` is true on connection error or status > 299.
- `Dredd.py` — runs the `weaveworksdemos/openapi` image with `api-spec/`
  mounted at `/tmp/specs/`, the given container links, the `<service>.json`
  spec, and `hooks.js`, returning its output.

### `unit.py`

Runs `go test -v -covermode=count -coverprofile=coverage.out` inside a
`golang:1.7` container, mounting the vendored GOPATH at `/go/src/` and the code
at its import path. The resulting `coverage.out` lands in the repository and is
uploaded to Coveralls by CI.

### `container.py`

Accepts `--tag` (default `latest`) to choose the `weaveworksdemos/catalogue`
and `weaveworksdemos/catalogue-db` image tags. For each test it:

1. starts `catalogue-db` with an empty root password and
   `MYSQL_DATABASE=socksdb`, then sleeps 30 s for MySQL to initialise;
2. starts `catalogue` linked to it as `catalogue-db` and resolves its IP;
3. tears both down afterwards.

Tests:

- `test_catalogue_has_item_id` — the first item of `GET /catalogue` has an `id`.
- `test_catalogue_has_image` — every `imageUrl` of every listed sock is fetchable
  with non-zero `Content-Length` and `Content-Type: image/jpeg`.
- `test_api_validated` — runs Dredd against `http://catalogue/` (linking the
  service and the DB as `mysql`) and asserts the output contains `0 failing`
  and `0 errors`.

`wait_or_fail` is meant to poll the endpoint up to 20 times, but the decrement
and sleep are inside the `if limit == 0` branch, so it actually keeps polling
until the API responds and never fails on its own.

The tests address the service on port 80, while the current service image runs
with `-port=8080`; see the port note in
[Build, Deployment, and Observability](../operations/build-deploy-observability.md).

## Dredd contract tests and `hooks.js`

`api-spec/catalogue.json` (Swagger 2.0) defines expected status codes and
response schemas for `/catalogue`, `/catalogue/{id}`, `/catalogue/size`, and
`/tags`. `api-spec/hooks.js` makes each transaction self-contained:

- `beforeAll` connects as `root` using the linked MySQL container's environment
  (`MYSQL_PORT_3306_TCP_ADDR`, `MYSQL_ENV_MYSQL_ROOT_PASSWORD`,
  `MYSQL_ENV_MYSQL_DATABASE`) and attempts to create `catalogue_user`; errors are
  only logged (the statement contains a stray `);`).
- `beforeEach` creates the `sock`, `tag`, and `sock_tag` tables and inserts 9
  socks, 11 tags, and their links.
- `afterEach` drops all three tables.

The spec's example ID `a0a4f044-b040-410d-8ead-4de0446aec7e` is one of the
seeded socks, so `GET /catalogue/{id}` resolves. When the API contract changes,
update the spec, `hooks.js` seed data, and the [HTTP API Reference](../api/http-api.md)
together.

## Running everything

```sh
make test          # build.sh (GROUP=weaveworksdemos COMMIT=test), unit.py, container.py --tag $(TAG)
./test/test.sh unit.py
./test/test.sh container.py --tag <image-tag>
```

`make test` passes `--tag $(TRAVIS_COMMIT)`; outside Travis set `TAG`
explicitly, e.g. `make test TAG=test`, to match the images `build.sh` just
built. In GitHub Actions `container.py` runs without `--tag` and therefore uses
`latest` images.

`test.sh` uses `sudo docker` on non-macOS hosts, so the invoking user needs
sudo rights or the command must be adapted.
