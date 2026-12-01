---
type: quickstart
title: Catalogue Quickstart
description: Orientation to the deprecated Sock Shop catalogue microservice — a read-only Go/go-kit REST service over MySQL — with a repository map, build/run/test commands, and a routing table to the rest of the wiki.
tags: [quickstart, overview, go, microservices-demo]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:32:57.290Z
sources:
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
generated: { by: "claude-code", at: "2026-12-01T12:32:57.290Z" }
---

# Catalogue Quickstart

The catalogue is the product-catalogue microservice of the Weaveworks
"Sock Shop" microservices demo. It is a small **read-only** Go service built
with go-kit that lists socks, counts them, fetches one by ID, lists tags,
reports health, and serves product images, all backed by a MySQL `socksdb`
database. The README marks the repository as **DEPRECATED**; the toolchain is
Go 1.7-era with dependencies pinned through `gvt` (`vendor/manifest`).

## Repository map

| Path | What it is |
| --- | --- |
| `service.go` | `Service` interface, `Sock`/`Health` types, SQL implementation, pagination (`cut`) |
| `logging.go` | Logging middleware decorating `Service` |
| `endpoints.go` | go-kit endpoints + request/response structs, OpenTracing spans |
| `transport.go` | HTTP routes, decoders/encoders, error encoder, circuit breakers, images, `/metrics` |
| `cmd/cataloguesvc/main.go` | Binary entrypoint: flags, logger, tracer, DB, wiring, HTTP server |
| `service_test.go` | Go unit tests (go-sqlmock) |
| `api-spec/` | Swagger spec and Dredd hooks for contract tests |
| `docker/catalogue/`, `docker/catalogue-db/` | Service and seeded MySQL images |
| `images/` | Product images served under `/catalogue/images/` |
| `test/` | Dockerised Python test harness (unit, container, Dredd) |
| `scripts/build.sh`, `Makefile` | Image build and test entrypoints |
| `.github/workflows/main.yml`, `.travis.yml`, `cloudbuild.yaml` | CI/CD pipelines |

## Common tasks

**Build locally** (repository must live at
`$GOPATH/src/github.com/microservices-demo/catalogue`):

```sh
go get -u github.com/FiloSottile/gvt && gvt restore
cd cmd/cataloguesvc && go build -o catalogue
./catalogue -port=8080 -DSN='user:pass@tcp(host:3306)/socksdb' -images=../../images/
```

**Run with Docker Compose:** `docker-compose build && docker-compose up`
(add `-f docker-compose-zipkin.yml` for tracing with a Zipkin UI on port 9411).
Note the image listens on 8080 internally while compose maps `8080:80`; see
[Build, Deployment, and Observability](operations/build-deploy-observability.md).

**Try it:**

```sh
curl http://localhost:8080/health
curl 'http://localhost:8080/catalogue?tags=blue,geek&page=1&size=5'
curl http://localhost:8080/catalogue/size
curl http://localhost:8080/tags
```

**Test:** `make test` builds images and runs the unit and container suites;
`go test ./...`-style unit runs work directly in a GOPATH checkout. See
[Testing Strategy](testing/testing-strategy.md).

## Key facts to keep in mind

- All routes are `GET` and read-only; there is no write path or auth.
- Tag filters are any-of (OR); the `sort` parameter does not affect ordering;
  pagination is done in memory after loading all matching rows.
- `GET /catalogue/{id}` returns 404 for any DB error, not just missing IDs.
- `/health` always returns 200; check the `catalogue-db` status in the body.

## Where to go next

| If you need to… | Read |
| --- | --- |
| Understand how a request flows through the layers, or add middleware | [Service Architecture and Request Flow](architecture/service-layers.md) |
| Call or change an endpoint, parameters, response shapes, error codes | [HTTP API Reference](api/http-api.md) |
| Change the schema, seed data, or SQL; understand filter/sort/paging quirks | [Catalogue Database and Query Behavior](data/catalogue-database.md) |
| Configure, containerise, deploy, publish images, or use metrics/tracing/logs | [Build, Deployment, and Observability](operations/build-deploy-observability.md) |
| Write or run unit, container, or contract tests | [Testing Strategy](testing/testing-strategy.md) |
