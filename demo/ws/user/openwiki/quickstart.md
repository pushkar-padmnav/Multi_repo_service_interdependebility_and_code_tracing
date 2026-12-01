---
type: quickstart
title: Quickstart
description: Orientation for the deprecated microservices-demo user service — a Go/go-kit HTTP service storing customer accounts, addresses and cards in MongoDB — with build, run and test commands and a map of where to look for common tasks.
tags: [quickstart, overview, go, microservices-demo]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.481Z
sources:
  - id: openwiki-source-29b4b6da030f0cb9e2e31279
    resource: repo://main.go
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
generated: { by: "claude-code", at: "2026-12-01T12:26:31.481Z" }
---

# Quickstart

## What this is

`github.com/microservices-demo/user` is the **user service** of the Weaveworks
"Sock Shop" microservices demo (the README marks it **DEPRECATED**). It is a
single Go binary that provides:

- customer login (HTTP Basic Auth) and registration with salted SHA-1 passwords;
- CRUD-style access to customers, addresses and payment cards as HAL+JSON;
- `/health` and Prometheus `/metrics`, with optional Zipkin tracing.

Data lives in MongoDB (`users` database, collections `customers`, `addresses`,
`cards`). The code follows go-kit layering: `api` (service, middlewares,
endpoints, transport) → `db` (pluggable backend facade) → `db/mongodb`; shared
models are in `users`.

## Repository map

| Path | Contents |
| --- | --- |
| `main.go` | Flags, logger, tracer, DB connect loop, service wiring, HTTP server |
| `api/` | `Service` interface + implementation, logging/metrics middlewares, endpoints, HTTP routes |
| `users/` | `User`, `Address`, `Card` models, salts, card masking, HAL links |
| `db/` | `Database` interface, backend registry, link-decorating facade |
| `db/mongodb/` | mgo-based MongoDB backend |
| `docker/` | Release image for the service and seeded `user-db` MongoDB image |
| `apispec/` | Swagger spec, Dredd hooks, json-server mock data |
| `Makefile`, `.github/workflows/`, `scripts/` | Build, test, CI and image push |

## Build, run, test

Dependencies are vendored with glide (Go 1.7 era, GOPATH layout):

```bash
make deps                     # install glide + vendor deps
go build -o bin/user .        # README's "make build" target does not exist
```

Run locally against the seeded database:

```bash
docker-compose up -d user-db
./bin/user -port=8080 -database=mongodb -mongo-host=localhost:27017
curl http://localhost:8080/health
curl http://localhost:8080/customers
curl -u Eve_Berger:eve http://localhost:8080/login
```

`-database` (or `USER_DATABASE`) is mandatory; the process exits immediately
without it and otherwise retries the DB connection until it succeeds. Default
port is 8084.

Test:

```bash
glide novendor | xargs go test -v   # unit tests (db/mongodb needs a local mongod)
make test                           # same, inside Docker
make dockertest                     # smoke + Swagger/Dredd contract tests
```

## Where to look

| Task | Page |
| --- | --- |
| Understand how a request flows through the code, or add a new operation | [Service Layering](architecture/service-layering.md) |
| Look up routes, request/response formats, status codes | [HTTP API](api/http-api.md) |
| Password hashing, login semantics, model fields, card masking, `_links` | [Accounts and Data Model](domain/accounts-and-data-model.md) |
| MongoDB schema, create/delete semantics, adding a storage backend, seed data | [Database and MongoDB](persistence/database-and-mongodb.md) |
| Flags/env vars, Docker images, compose, CI and image publishing | [Configuration and Deployment](operations/configuration-and-deployment.md) |
| Logs, metrics, tracing spans, health check | [Observability](operations/observability.md) |
| Running and writing tests | [Testing Strategy](testing/test-strategy.md) |

## Gotchas worth knowing

- Nearly every failure (not found, invalid id, decode error) is HTTP 500; only
  bad credentials yield 401. `/health` always returns 200.
- `DELETE /<entity>/<id>` uses the path segment as the Mongo collection name.
- `docker-compose.yml` publishes `8080:80`, which does not match the port the
  built image listens on.
