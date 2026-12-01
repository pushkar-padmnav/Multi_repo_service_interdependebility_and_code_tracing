---
type: quickstart
title: Quickstart
description: Orientation for the user (identity) microservice — what it does, how the Go packages are layered, how to run and test it locally, and which wiki page to read for common tasks.
tags: [quickstart, overview, onboarding]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.982Z
sources:
  - id: openwiki-source-85ab9080a3ac21fb8cff1ec0
    resource: repo://api/service_test.go
  - id: openwiki-source-6c1a5bd9d5bde0b45d127d6c
    resource: repo://api/service.go
  - id: openwiki-source-09d4c6d858a17cb5b0954847
    resource: repo://docker/user-db/scripts/customer-insert.js
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
generated: { by: "claude-code", at: "2026-11-30T12:14:35.982Z" }
---

# Quickstart

This repository is the **user** microservice of a demo e-commerce system
(Go module path `github.com/microservices-demo/user`). It stores customers,
their addresses and payment cards in MongoDB, authenticates logins with HTTP
Basic credentials, and serves everything as HAL-flavoured JSON over a REST API
built with go-kit.

## Code map

| Path | What lives there |
| --- | --- |
| `main.go` | flags, logger, tracer, DB connect loop, middleware wiring, HTTP server |
| `api/service.go` | business logic (`Service` interface, `fixedService`, password hashing) |
| `api/middlewares.go` | logging and Prometheus service decorators |
| `api/endpoints.go` | go-kit endpoints and response shaping |
| `api/transport.go` | mux routes, request decoders, response/error encoders |
| `db/db.go` | `Database` interface, backend registry, facade functions |
| `db/mongodb/` | MongoDB implementation |
| `users/` | `User`, `Address`, `Card` types and HATEOAS links |
| `apispec/` | Swagger spec, contract-test hooks, mock data |
| `docker/`, `Dockerfile*`, `docker-compose*.yml`, `Makefile`, `scripts/` | build, images, local stacks, CI |

Request path: router → decoder → endpoint → instrumenting → logging →
`fixedService` → `db` facade → MongoDB.

## Run it

The service needs `USER_DATABASE=mongodb` (or `-database=mongodb`) and a
reachable MongoDB via `MONGO_HOST`; it listens on `-port` (default 8084).

- Quickest local stack: `make dockerruntest` builds a pre-seeded MongoDB image
  and the dev service image and starts them, with the API on
  `http://localhost:8084`.
- With tracing: `docker-compose -f docker-compose-zipkin.yml up` (service on
  8084, Zipkin UI on 9411).
- Try it: `curl localhost:8084/customers`, `curl localhost:8084/health`,
  `curl -u Eve_Berger:eve localhost:8084/login` (seeded demo user).

## Test it

- `make test` — all Go tests inside a Docker image that provides `mongod`.
- `make dockertest` — smoke test plus Swagger contract test against a running
  container.

## Where to go next

| Task | Read |
| --- | --- |
| Understand the layering or startup behaviour | [Service Architecture and Startup](architecture/overview.md) |
| Add or change an endpoint, status code, or response shape | [HTTP API and Request Flow](architecture/http-api.md) |
| Change how data is stored, add a backend, debug Mongo behaviour | [Persistence Layer and MongoDB Backend](architecture/persistence.md) |
| Change fields, JSON exposure, or `_links` | [Domain Model and HATEOAS Links](concepts/domain-model-and-hateoas.md) |
| Work on login, registration or password handling | [Login, Registration and Password Hashing](concepts/authentication.md) |
| Logs, metrics, traces | [Logging, Metrics and Tracing](operations/observability.md) |
| Flags, env vars, Docker images, compose, release | [Configuration, Build and Deployment](operations/build-and-deploy.md) |
| Write or run tests | [Testing Strategy](testing/testing-strategy.md) |
