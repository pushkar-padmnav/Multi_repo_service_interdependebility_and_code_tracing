---
type: architecture
title: Request Pipeline and Service Wiring
description: How cmd/inventorysvc wires the go-kit layers — service, logging middleware, traced endpoints, circuit-breaking HTTP handlers, Prometheus instrumentation — and how requests, errors, and shutdown flow through them.
tags: [inventory, go-kit, architecture, http, circuit-breaker, startup]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:35.185Z
sources:
  - id: openwiki-source-9cd86c662ef544634b52e8e2
    resource: repo://cmd/inventorysvc/main.go
  - id: openwiki-source-7ee55b5944ae99b39712fb2f
    resource: repo://endpoints.go
  - id: openwiki-source-7a406599a09e47d28454bb44
    resource: repo://transport.go
generated: { by: "claude-code", at: "2026-11-30T12:14:35.185Z" }
---

# Request Pipeline and Service Wiring

The service follows the go-kit three-layer layout, with each layer in its own file
of package `inventory` and the process wiring in `cmd/inventorysvc/main.go`:

```
HTTP client
  → Prometheus Instrument middleware (main.go)
  → gorilla/mux router (transport.go)
  → go-kit httptransport.Server: decode → circuit breaker → endpoint → encode
  → OpenTracing TraceServer span (endpoints.go)
  → endpoint function: typed request → Service call → typed response
  → LoggingMiddleware (logging.go)
  → inventoryService → MySQL (service.go)
```

## Startup (`cmd/inventorysvc/main.go`)

1. **Flags.** `-port` (default `80`), `-images` (default `./images/`), `-DSN`
   (default `inventory_user:default_password@tcp(inventory-db:3306)/lampsdb`), and
   `-zipkin` (default from the `ZIPKIN` env var). The container image runs
   `/app -port=8080`. The process also prints the image directory, its absolute
   path, the working directory, and a file listing to stderr as a debugging aid.
2. **Logger.** A logfmt logger on stderr with `ts` and `caller` fields.
3. **Tracer.** A `NoopTracer` when no Zipkin address is set; otherwise a Zipkin
   HTTP collector and tracer. Zipkin setup failures exit the process. The tracer
   is also installed as the global OpenTracing tracer. See
   [Observability](../operations/observability.md).
4. **Database.** `sqlx.Open("mysql", dsn)`; a failed `Ping` is only logged — the
   service starts without a reachable database and reports it through
   `/health`.
5. **Service.** `NewInventoryService(db, logger)` wrapped by
   `LoggingMiddleware(logger)`. `Middleware func(Service) Service` is the
   extension seam for further cross-cutting decorators.
6. **Endpoints.** `MakeEndpoints(service, tracer)`.
7. **Router.** `MakeHTTPHandler(ctx, endpoints, images, logger, tracer)`.
8. **HTTP middleware.** The router is wrapped with
   `middleware.Instrument` from `github.com/acmecorp/common/middleware`, recording
   the `http_request_duration_seconds` histogram.
9. **Serve and wait.** `http.ListenAndServe` runs in one goroutine and a
   SIGINT/SIGTERM listener in another; both send to an error channel, and `main`
   logs the first value as `exit` and returns. There is no graceful drain of
   in-flight requests.

## Endpoint layer (`endpoints.go`)

`Endpoints` holds one `endpoint.Endpoint` per service method. Each `Make*Endpoint`
asserts the decoded request struct, calls the service, and returns a response
struct carrying the result plus the error. The endpoint also returns the service
error itself (except Health, which has no error), and every endpoint is wrapped
in `opentracing.TraceServer` with an operation name equal to its route, e.g.
`GET /inventory/{id}`.

## Transport layer (`transport.go`)

`MakeHTTPHandler` builds a `mux.Router` with one go-kit `httptransport.Server` per
route. For each route:

- The endpoint is wrapped in its own `gobreaker` circuit breaker named after the
  method (`List`, `Count`, `Get`, `Tags`, `Health`) with `Timeout: 30s` — the
  time an open breaker waits before half-opening. Other settings use gobreaker
  defaults, so a breaker opens after more than five consecutive failures. Any
  endpoint error counts as a failure, including `ErrNotFound` for unknown IDs.
- A `ServerBefore` hook extracts trace context from incoming headers
  (`opentracing.FromHTTPRequest`).
- Shared options install the error logger and `encodeError`.

Non-endpoint routes: `/inventory/images/` serves static files from the image
directory via `http.FileServer`, and `/metrics` exposes the Prometheus handler.
`/health` is registered with `PathPrefix`, so any path beginning with `/health`
matches.

Route order matters: `/inventory/size` is registered before `/inventory/{id}`,
so `size` is not treated as an ID. Route and parameter details are in the
[HTTP API Reference](../reference/http-api.md).

## Error flow

Because the endpoints return service errors, go-kit's server calls the error
encoder rather than the response encoder whenever a service call fails.
`encodeError` maps `ErrNotFound` to 404 and everything else to 500, and writes a
JSON body `{error, status_code, status_text}`. It calls `WriteHeader` before
setting `Content-Type`, so that header is not actually applied to error
responses. `encodeGetResponse` also has an error branch, but on this path it is
not reached because the endpoint has already reported the error.

The service's own error mapping (which DB failures become `ErrNotFound` vs
`ErrDBConnection`) is described in
[Catalog Data Model and Queries](catalog-queries.md).

## Response encoding

`encodeResponse` writes JSON with `application/json; charset=utf-8`. Two encoders
are special: `encodeListResponse` writes the bare lamp array instead of the
wrapping `listResponse`, because clients expect an array; and the Count, Tags,
and Health responses are encoded as their wrapper structs (`{"size", "err"}`,
`{"tags", "err"}`, `{"health"}`).
