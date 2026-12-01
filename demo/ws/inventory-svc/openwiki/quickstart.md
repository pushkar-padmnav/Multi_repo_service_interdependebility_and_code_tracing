---
type: overview
title: Inventory Service Quickstart
description: Orientation to the Go inventory microservice of the lamp shop demo — what it serves, how its go-kit layers fit together, how to run, build, and test it, and which wiki page to read for each task.
tags: [inventory, overview, quickstart, go-kit, navigation]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.185Z
sources:
  - id: openwiki-source-9cd86c662ef544634b52e8e2
    resource: repo://cmd/inventorysvc/main.go
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
generated: { by: "claude-code", at: "2026-11-30T12:14:35.185Z" }
---

# Inventory Service Quickstart

`inventory` is a small, read-only Go microservice for the "Lamps Shop" demo. It
serves a catalog of lamp products, their tags, and product images over a JSON
HTTP API, backed by a MySQL database (`lampsdb`). It is built with go-kit and
imported as `github.com/microservices-demo/inventory`.

## Layer map

| File | Layer | Responsibility |
| --- | --- | --- |
| `service.go` | Service | `Service` interface, `Lamp` model, SQL queries, pagination, error mapping |
| `logging.go` | Middleware | Per-method logging decorator |
| `endpoints.go` | Endpoints | Request/response structs, OpenTracing spans |
| `transport.go` | HTTP transport | mux routes, decoding/encoding, circuit breakers, images, `/metrics` |
| `cmd/inventorysvc/main.go` | Process | Flags, logger, tracer, DB, wiring, Prometheus middleware, shutdown |

The HTTP surface is `GET /inventory`, `/inventory/size`, `/inventory/{id}`,
`/tags`, `/health`, `/inventory/images/*`, and `/metrics`.

## Run, build, test

- **Run locally:** `docker-compose up --build` starts the app and a seeded MySQL
  (`docker-compose-zipkin.yml` adds Zipkin tracing). Note the image listens on
  8080 while compose maps host 8080 to container port 80.
- **Binary flags:** `-port`, `-images`, `-DSN`, `-zipkin` (or `ZIPKIN`).
- **Build images:** `GROUP=<org> COMMIT=<tag> ./scripts/build.sh`, or
  `make release`; CI uses `cloudbuild.yaml`.
- **Test:** `make test` builds images, runs Go unit tests in Docker, then the
  container + Dredd contract tests. The Go tests in `service_test.go` use
  go-sqlmock and need no database.

## Where to go next

| If you need to… | Read |
| --- | --- |
| Change a query, filter, pagination, or the data model | [Catalog Data Model and Queries](architecture/catalog-queries.md) |
| Add a route, middleware, or change error handling | [Request Pipeline and Service Wiring](architecture/request-pipeline.md) |
| Know parameters, defaults, and response shapes | [HTTP API Reference](reference/http-api.md) |
| Build, package, configure, or deploy | [Build, Packaging and Deployment](operations/build-and-deploy.md) |
| Inspect logs, traces, metrics, or health | [Observability](operations/observability.md) |
| Add or run tests, or debug Dredd | [Testing Strategy](testing/test-strategy.md) |

## Gotchas worth knowing up front

- The `sort` parameter is bound as an SQL parameter and does not change order.
- Tag filters match lamps with **any** listed tag.
- `Get` turns every database error into 404 `not found`.
- `/health` always returns 200; check the `inventory-db` entry for DB status.
- `images/` and `vendor/manifest` are required by the Docker build but are not
  tracked in this repository.
