---
type: operations
title: "Observability: Logging, Metrics, Tracing, Health"
description: How the user service emits logfmt logs, Prometheus metrics (per-method service metrics and an HTTP latency histogram on /metrics), OpenTracing spans exported to Zipkin, and what the /health endpoint reports.
tags: [observability, logging, prometheus, opentracing, zipkin, health]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:31.481Z
sources:
  - id: openwiki-source-f064c0fdeeb52b19a4659b8d
    resource: repo://api/endpoints.go
  - id: openwiki-source-8ed72e95c730b0b4741c01c4
    resource: repo://api/middlewares.go
  - id: openwiki-source-6c1a5bd9d5bde0b45d127d6c
    resource: repo://api/service.go
  - id: openwiki-source-c7082f786d2365ae82dc06af
    resource: repo://api/transport.go
  - id: openwiki-source-29b4b6da030f0cb9e2e31279
    resource: repo://main.go
generated: { by: "claude-code", at: "2026-12-01T12:26:31.481Z" }
---

# Observability: Logging, Metrics, Tracing, Health

Observability is layered around the go-kit service stack described in
[Service Layering](../architecture/service-layering.md).

## Logging

`main.go` creates a go-kit logfmt logger on **stderr** with `ts` (UTC) and
`caller` fields. It is used for startup messages, transport errors
(`httptransport.ServerErrorLogger`) and by `LoggingMiddleware`, which writes one
line per `Service` call after it completes:

- always `method` and `took` (duration);
- `GetUsers`/`GetAddresses`/`GetCards`: `id` (or `all`) and result count;
- `Register`/`PostUser`: `username` and `email` (passwords never logged);
- `PostAddress`: street, number and user id;
- `PostCard`: the card number **masked** to its last four digits, and user id;
- `Delete`: entity and id; `Health`: number of entries.

Errors are not logged by the middleware; they surface via the transport error
logger. DB connection retries during startup are logged with the standard
library `log` package.

## Metrics

Two independent sets of Prometheus metrics exist, both exposed on
`GET /metrics` (mounted on the router via `promhttp.Handler()`):

1. **Service-level** (`NewInstrumentingService`, wired in `main.go`):
   - `microservices_demo_user_request_count` — counter labelled `method`
     (`login`, `register`, `postUser`, `getUsers`, `postAddress`,
     `getAddresses`, `postCard`, `getCards`, `delete`, `health`).
   - `microservices_demo_user_request_latency_microseconds` — summary labelled
     `method`. Despite the name, values are observed in **seconds**
     (`time.Since(begin).Seconds()`).
2. **HTTP-level** (`weaveworks/common` `middleware.Instrument` wrapping the
   router): `http_request_duration_seconds` histogram with default buckets and
   labels `method`, `path` (route name from the mux router), `status_code` and
   `isWS`.

## Tracing

OpenTracing is configured in `main.go`:

- With `-zipkin`/`ZIPKIN` unset, a `NoopTracer` is installed.
- Otherwise a Zipkin HTTP collector and tracer are created with the service name
  `user` and the local `ip:port` as the recorder host; it is set as the global
  tracer.

Span structure per request:

1. `opentracing.FromHTTPRequest` (transport `ServerBefore`) extracts any
   incoming trace context from headers.
2. `opentracing.TraceServer` wraps each endpoint with a server span named after
   the route, e.g. `GET /customers`, `POST /cards`, `DELETE /`.
3. Each endpoint starts an inner span (e.g. `login user`, `get users`,
   `post card`, `health check`) tagged `service=user`.
4. Read endpoints add child spans around data access: `users from db` and
   `attributes from db` for customers, `addresses from db` for addresses. The
   cards endpoint also labels its DB span `addresses from db` (a copy-paste
   naming quirk), and the address GET endpoint's inner span is named
   `get users`.

Trace context is not propagated into the MongoDB driver; DB spans are timing
wrappers only. `docker-compose-zipkin.yml` runs a local Zipkin plus a seeding
container that issues a few requests so traces appear at
`http://localhost:9411`.

## Health check

`GET /health` calls `Service.Health()`, which pings the database and returns two
entries:

```json
{"health": [
  {"service": "user",    "status": "OK",          "time": "..."},
  {"service": "user-db", "status": "OK" | "err",  "time": "..."}
]}
```

The endpoint always responds **HTTP 200**, even when the database ping fails;
consumers (orchestrator probes, dashboards) must inspect the `user-db` status
rather than the status code. Health calls are counted and logged like any other
service method.
