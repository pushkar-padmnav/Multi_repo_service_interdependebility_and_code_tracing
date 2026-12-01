---
type: operations
title: Logging, Metrics and Tracing
description: How the user service emits logfmt logs per service call, exposes Prometheus service and HTTP metrics on /metrics, and produces OpenTracing spans sent to Zipkin when configured.
tags: [observability, logging, metrics, prometheus, tracing, zipkin]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.982Z
sources:
  - id: openwiki-source-f064c0fdeeb52b19a4659b8d
    resource: repo://api/endpoints.go
  - id: openwiki-source-8ed72e95c730b0b4741c01c4
    resource: repo://api/middlewares.go
  - id: openwiki-source-c7082f786d2365ae82dc06af
    resource: repo://api/transport.go
  - id: openwiki-source-29b4b6da030f0cb9e2e31279
    resource: repo://main.go
generated: { by: "claude-code", at: "2026-11-30T12:14:35.982Z" }
---

# Logging, Metrics and Tracing

All three signals are wired in `main.go` around the go-kit layers described in
[Service Architecture and Startup](../architecture/overview.md).

## Logging

`main` creates a go-kit logfmt logger on **stderr** with `ts` (UTC) and
`caller` fields. It is used for startup/exit messages, by the HTTP transport's
`ServerErrorLogger` (logs every endpoint/decoder error), and by
`api.LoggingMiddleware`.

`LoggingMiddleware` wraps each service call and logs, after it returns, the
`method` name and elapsed time (`took`) plus method-specific fields:

| Method | Extra fields |
| --- | --- |
| `Register` | `username`, `email` |
| `PostUser` | `username`, `email`, `result` (named return, logged as returned) |
| `GetUsers`, `GetAddresses`, `GetCards` | `id` (`all` when empty), `result` = number of items |
| `PostAddress` | `street`, `number`, `user` |
| `PostCard` | `card` (masked to last four digits), `user` |
| `Delete` | `entity`, `id` |
| `Health` | `result` = number of health entries |
| `Login` | none |

Errors are not included in these middleware lines; they appear via the
transport error logger. Passwords are never logged.

## Metrics

Three Prometheus metric families are registered:

| Metric | Type | Labels | Source |
| --- | --- | --- | --- |
| `microservices_demo_user_request_count` | counter | `method` | `NewInstrumentingService` |
| `microservices_demo_user_request_latency_microseconds` | summary | `method` | `NewInstrumentingService` |
| `http_request_duration_seconds` | histogram (default buckets) | `method`, `path`, `status_code`, `isWS` | `commonMiddleware.Instrument` around the router |

The instrumenting service records one count and one latency observation per
service call, using lower-camel method labels (`login`, `register`,
`postUser`, `getUsers`, `postAddress`, `getAddresses`, `postCard`, `getCards`,
`delete`, `health`). Despite its name, the latency summary observes **seconds**
(`time.Since(begin).Seconds()`).

The HTTP histogram uses the mux router as its `RouteMatcher` so `path` is the
route template rather than the raw URL. Metrics are scraped from `GET /metrics`
on the service port (served by `promhttp.Handler()` in `api/transport.go`).

## Tracing

Tracing uses OpenTracing with a Zipkin backend:

- With `-zipkin`/`ZIPKIN` empty, a `NoopTracer` is installed and spans cost
  nothing.
- Otherwise `main` creates a Zipkin HTTP collector for that URL and a tracer
  whose recorder identifies the service as `user` at `<local-ip>:<port>`.
  `docker-compose-zipkin.yml` points it at `http://zipkin:9411/api/v1/spans`.

Each request produces:

1. a server span joined from incoming headers by the transport's `ServerBefore`
   hook, named after the route (`"GET /customers"`, `"POST /cards"`,
   `"DELETE /"`, …);
2. the same route name via `opentracing.TraceServer` on the endpoint;
3. an in-endpoint span (`"login user"`, `"get users"`, `"post card"`, …) tagged
   `service=user`;
4. for GETs, child spans around DB work (`"users from db"`, `"attributes from
   db"`, `"addresses from db"`).

Some names are copy-paste artefacts: the address GET endpoint's span is named
`"get users"`, and the card GET endpoint's DB child span is named
`"addresses from db"`. Keep this in mind when searching Zipkin.

Related: [HTTP API and Request Flow](../architecture/http-api.md),
[Configuration, Build and Deployment](build-and-deploy.md).
