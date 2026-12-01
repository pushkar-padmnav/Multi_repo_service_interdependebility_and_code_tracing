---
type: testing
title: Testing Strategy
description: The inventory service's three test layers — Go unit tests with go-sqlmock, Dockerized container tests against a real MySQL image, and Dredd validation against the Swagger spec — and how the Python harness runs them.
tags: [inventory, testing, go-test, sqlmock, dredd, docker, python]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.185Z
sources:
  - id: openwiki-source-3b8966d4cef96738b47d7809
    resource: repo://api-spec/hooks.js
  - id: openwiki-source-582b7d514f988de607620090
    resource: repo://service_test.go
  - id: openwiki-source-6a3773a6831b1c3d005f24fa
    resource: repo://test/container.py
  - id: openwiki-source-fc9a7636d2bb0d1810b13cf4
    resource: repo://test/test.sh
  - id: openwiki-source-4e0e1bd1a9776842b23f2e9c
    resource: repo://test/unit.py
  - id: openwiki-source-e3ecbf5943d51162691b18d1
    resource: repo://test/util/Dredd.py
generated: { by: "claude-code", at: "2026-11-30T12:14:35.185Z" }
---

# Testing Strategy

Testing has three layers, all orchestrated by `make test` (see
[Build, Packaging and Deployment](../operations/build-and-deploy.md)):

1. `GROUP=acmedemo COMMIT=test ./scripts/build.sh` builds the app and DB images.
2. `./test/test.sh unit.py` runs the Go unit tests in Docker.
3. `./test/test.sh container.py --tag $(TAG)` starts containers and runs HTTP and
   Dredd contract tests.

## Harness (`test/test.sh`, `test/Dockerfile`, `test/util/`)

`test.sh` builds a `test-container` image (Python 3.6 Alpine with a Docker 1.8.3
client and `requests`) if it does not exist, then runs `python test/<script>`
inside it with the repository mounted at the same path and `GOPATH` set to
`$PWD/vendor`. It mounts `/var/run/docker.lamp` rather than the usual
`/var/run/docker.sock`, so the inner Docker client needs another way to reach
the daemon. Helpers in `test/util/`:

- `Docker` — shells out to the `docker` CLI (run, inspect IP, `rm -f`), raising
  on non-zero exit; generates random container-name suffixes.
- `Api.noResponse(url)` — true on connection error or status > 299.
- `Dredd` — runs the `acmedemo/openapi` image with `api-spec/` mounted at
  `/tmp/specs/`, validating `/tmp/specs/<service>.json` against an endpoint with
  `hooks.js`.

## Go unit tests (`service_test.go`, run by `test/unit.py`)

`unit.py` runs `go test -v -covermode=count -coverprofile=coverage.out` in a
`golang:1.7` container with sources at
`/go/src/github.com/microservices-demo/inventory` and the vendor GOPATH mounted
at `/go/src/`. Running locally requires the same GOPATH layout and the
dependencies (`go-kit`, `sqlx`, `go-sqlmock.v1`).

The tests build `inventoryService` on a `go-sqlmock` database:

- `TestInventoryServiceList` — stubbed rows check that `image_url_*` and the
  comma-joined `tag_name` are folded into `ImageURL` and `Tags`, and that
  pagination slices correctly. Mocks match `SELECT *` and return pre-ordered
  rows, so neither the generated SQL, the tag filter, nor ordering is actually
  verified.
- `TestInventoryServiceCount` — prepared-statement path returns the stubbed
  count.
- `TestInventoryServiceGet` — an empty result yields `ErrNotFound`; a row yields
  the expected lamp.
- `TestInventoryServiceTags` — returns all tag rows in order.
- `TestCut` — table test of the in-memory pagination edges.

See [Catalog Data Model and Queries](../architecture/catalog-queries.md) for the
behavior under test. There are no Go tests for endpoints, transport, or logging.

## Container tests (`test/container.py`)

`setUp` starts `acmedemo/inventory-db:<TAG>` with a random name, an empty root
password, and `MYSQL_DATABASE=lampsdb`, sleeps 30 seconds for MySQL to come up,
then starts `acmedemo/inventory:<TAG>` linked as `inventory-db` so the default
DSN resolves. `tearDown` removes both containers. Tests:

- `test_inventory_has_item_id` — `/inventory` returns items with `id`.
- `test_inventory_has_image` — every `imageUrl` is fetchable with non-zero
  length and `image/jpeg` content type. Several seed rows reference `.jpg`
  files, so this depends on the files served from `images/`.
- `test_api_validated` — runs Dredd against `http://inventory/` and asserts
  `0 failing` and `0 errors`.

The tests target port 80 on the container IP, while the image's default command
listens on 8080. `wait_or_fail` only decrements its retry limit inside the
failure branch, so it polls without sleeping and never times out while the API
is unreachable.

## Dredd hooks (`api-spec/hooks.js`)

Dredd validates the [HTTP API](../reference/http-api.md) against
`api-spec/inventory.json`. The hooks connect to MySQL through Docker link env
vars (`MYSQL_PORT_3306_TCP_ADDR`, `MYSQL_ENV_*`) as root:

- `beforeAll` creates `inventory_user` and grants access; the statement string
  ends with a stray `);`, so the batch reports a syntax error that is only
  logged.
- `beforeEach` creates the three tables and inserts a fixed catalog of nine
  lamps, eleven tags, and their links — the `dump.sql` data minus the
  "Acme special" lamp.
- `afterEach` drops `lamp_tag`, `lamp`, and `tag`.

Each transaction therefore runs against a freshly seeded schema. Because
`afterEach` drops the tables that `dump.sql` created, later test transactions
depend on `beforeEach` recreating them.
