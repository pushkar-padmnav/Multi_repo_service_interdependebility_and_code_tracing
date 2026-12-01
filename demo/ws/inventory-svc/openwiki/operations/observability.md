---
type: operations
title: "Observability: Logging, Tracing, Metrics, Health"
description: The inventory service's logfmt logging and per-method logging middleware, optional Zipkin tracing through OpenTracing, the Prometheus request-latency histogram at /metrics, and /health semantics.
tags: [inventory, observability, logging, tracing, zipkin, prometheus, health]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.185Z
sources:
  - id: openwiki-source-9cd86c662ef544634b52e8e2
    resource: repo://cmd/inventorysvc/main.go
  - id: openwiki-source-7ee55b5944ae99b39712fb2f
    resource: repo://endpoints.go
  - id: openwiki-source-aa0a5955273497a24e549f04
    resource: repo://logging.go
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
generated: { by: "claude-code", at: "2026-11-30T12:14:35.185Z" }
---

# Observability: Logging, Tracing, Metrics, Health

Four signals are available: structured logs, distributed traces, Prometheus
metrics, and a health endpoint. All are wired in `cmd/inventorysvc/main.go`;
see [Request Pipeline and Service Wiring](../architecture/request-pipeline.md) for
where each sits in the request path.

## Logging

`main` creates a go-kit logfmt logger on stderr and adds `ts` (UTC timestamp) and
`caller` fields. The same logger is passed to the service, the logging
middleware, the HTTP transport's error logger, and the Zipkin collector.

`LoggingMiddleware` (`logging.go`) decorates every `Service` method and, after
the call returns, logs one line with `method`, the inputs, a summary of the
result, `err` where applicable, and `took` (elapsed time):

| Method | Logged inputs | Result field |
| --- | --- | --- |
| List | `tags` (joined), `order`, `pageNum`, `pageSize` | `result` = number of lamps |
| Count | `tags` | `result` = count |
| Get | `id` | `lamp` = returned lamp ID |
| Tags | — | `result` = number of tags |
| Health | — | `result` = number of entries |

The service itself additionally logs `"database error", <err>` whenever a query
fails, before mapping the error (see
[Catalog Data Model and Queries](../architecture/catalog-queries.md)).

At startup `main` also prints the image directory, its absolute path, the working
directory, and the image file listing to stderr, which helps diagnose missing
images in a container.

## Tracing

Tracing is opt-in via the `-zipkin` flag, which defaults to the `ZIPKIN`
environment variable:

- Empty: an OpenTracing `NoopTracer` is used.
- Set: `main` discovers its local IP by opening a UDP "connection" to
  `8.8.8.8:80` (no packet needs to be sent), creates a Zipkin HTTP collector for
  the address, and builds a tracer with service name `inventory`. Any failure in
  this sequence exits the process with status 1. The recorder's host:port string
  formats the `port` flag pointer rather than its value, so the recorded port
  is a memory address, not the listen port.

In both cases the tracer is installed as the OpenTracing global tracer. Every
endpoint is wrapped in a server span named after its route (e.g.
`GET /inventory`), and each HTTP route joins incoming trace context from request
headers before the span starts. `docker-compose-zipkin.yml` provides a Zipkin
server on port 9411 and a seed container that calls the main endpoints to produce
sample traces (see [Build, Packaging and Deployment](build-and-deploy.md)).

## Metrics

`main` registers a Prometheus histogram `http_request_duration_seconds` with
labels `method`, `path`, `status_code`, and `isWS`, using default buckets. The
router is wrapped in `middleware.Instrument` (from the shared
`github.com/acmecorp/common/middleware` package) with the router as
`RouteMatcher`, so route templates label the observations. The default Prometheus
registry, including Go runtime metrics, is exposed at `GET /metrics`.

## Health

`GET /health` (registered as a path prefix) returns
`{"health": [...]}` with two entries:

- `{"service": "inventory", "status": "OK", "time": ...}` — always OK while the
  process serves requests.
- `{"service": "inventory-db", "status": "OK" | "err", "time": ...}` — the result
  of `db.Ping()`.

The endpoint never returns an error, so it answers HTTP 200 even when the
database is down; consumers must inspect the `inventory-db` status. Because the
startup ping failure is non-fatal, `/health` is the primary signal for database
connectivity.
