---
type: architecture
title: Service Architecture and Request Flow
description: How the catalogue microservice is layered with go-kit (service, logging middleware, traced endpoints, HTTP transport with circuit breakers), how main.go wires the layers, and how a request and its errors flow end to end.
tags: [architecture, go-kit, request-flow, middleware, tracing]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:32:57.290Z
sources:
  - id: openwiki-source-05fe2555aec9a2f415ca48cb
    resource: repo://cmd/cataloguesvc/main.go
  - id: openwiki-source-7ee55b5944ae99b39712fb2f
    resource: repo://endpoints.go
  - id: openwiki-source-aa0a5955273497a24e549f04
    resource: repo://logging.go
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
  - id: openwiki-source-7a406599a09e47d28454bb44
    resource: repo://transport.go
generated: { by: "claude-code", at: "2026-12-01T12:32:57.290Z" }
---

# Service Architecture and Request Flow

The catalogue is a single Go package (`github.com/microservices-demo/catalogue`)
plus a thin binary in `cmd/cataloguesvc`. It follows the classic go-kit
three-layer structure, with each layer in its own file:

| Layer | File | Responsibility |
| --- | --- | --- |
| Service | `service.go` | Transport-agnostic business logic; SQL against MySQL via `sqlx`. |
| Service middleware | `logging.go` | Decorates `Service` with structured per-call logging. |
| Endpoints | `endpoints.go` | Adapts each service method to a go-kit `endpoint.Endpoint` with request/response structs; adds OpenTracing server spans. |
| Transport | `transport.go` | Mounts endpoints on a gorilla/mux router with HTTP decoders/encoders, circuit breakers, and an error encoder. |
| Wiring | `cmd/cataloguesvc/main.go` | Parses flags, builds logger/tracer/DB, composes the layers, wraps HTTP instrumentation, runs the server. |

The service is **read-only**: nothing in the code writes to the database.

## The `Service` interface

`Service` (in `service.go`) defines five operations, each annotated with the
route it backs:

- `List(tags, order, pageNum, pageSize) ([]Sock, error)` — `GET /catalogue`
- `Count(tags) (int, error)` — `GET /catalogue/size`
- `Get(id) (Sock, error)` — `GET /catalogue/{id}`
- `Tags() ([]string, error)` — `GET /tags`
- `Health() []Health` — `GET /health`

`NewCatalogueService(db, logger)` returns the only concrete implementation,
`catalogueService`, which holds a `*sqlx.DB` and a go-kit logger. Its SQL and
row mapping are described in
[Catalogue Database and Query Behavior](../data/catalogue-database.md).

Two sentinel errors form the service's error vocabulary: `ErrNotFound` and
`ErrDBConnection`. Raw driver errors are logged and replaced with one of these,
so callers never see database details.

`Middleware` is declared as `func(Service) Service`, which is the extension
seam for cross-cutting behavior at the service level (logging is the only one
implemented; metrics and tracing are done at other layers).

## Logging middleware

`LoggingMiddleware(logger)` returns a `Middleware` that wraps every method. Each
wrapper uses a deferred closure with named return values so it can log the
method name, inputs, result size (or ID/count), error, and elapsed time
**after** the call completes. It never alters results.

## Endpoints

`MakeEndpoints(service, tracer)` builds an `Endpoints` struct with one endpoint
per method. Each `Make*Endpoint` function type-asserts the decoded request
struct, calls the service, and returns a response struct that carries both the
result and the error — while also returning the error as the endpoint's own
error. Every endpoint is wrapped by `opentracing.TraceServer` with an operation
name matching its route (for example `"GET /catalogue/{id}"`).

`HealthEndpoint` is the exception: it never returns an error.

## Transport

`MakeHTTPHandler(ctx, endpoints, imagePath, logger, tracer)` creates a
`mux.Router` and registers each endpoint as a go-kit `httptransport.Server`
with:

1. a `sony/gobreaker` circuit breaker named after the method (30 s timeout);
2. a route-specific request decoder (query string or path variable → request struct);
3. a response encoder (generic JSON, or special cases for list and get);
4. shared options: `ServerErrorLogger(logger)`, `ServerErrorEncoder(encodeError)`,
   and `ServerBefore(opentracing.FromHTTPRequest(...))` to extract incoming
   trace context from HTTP headers.

The router also serves static images and `/metrics`. Route-level details are in
the [HTTP API Reference](../api/http-api.md).

## Wiring in `main.go`

`main()` composes the layers in a fixed order:

1. Parse flags `-port`, `-images`, `-DSN`, `-zipkin` (the last defaults to the
   `ZIPKIN` env var) and print image-directory diagnostics to stderr.
2. Build a logfmt logger on stderr with `ts` and `caller` fields.
3. Build a tracer: a `NoopTracer` when no Zipkin address is set; otherwise a
   Zipkin HTTP collector/recorder. The tracer is installed globally.
4. `sqlx.Open("mysql", dsn)`, then `db.Ping()` purely for logging — a failed
   ping is logged but does **not** stop startup.
5. `service = NewCatalogueService(db, logger)` then
   `service = LoggingMiddleware(logger)(service)`.
6. `endpoints := MakeEndpoints(service, tracer)`.
7. `router := MakeHTTPHandler(ctx, endpoints, images, logger, tracer)`.
8. Wrap the router with weaveworks `middleware.Instrument`, which records the
   `http_request_duration_seconds` Prometheus histogram per route.
9. Start `http.ListenAndServe(":"+port, handler)` in a goroutine and wait on an
   error channel that also receives SIGINT/SIGTERM; whichever arrives first is
   logged as `exit` and the process ends.

Operational details of these flags and the surrounding containers are covered in
[Build, Deployment, and Observability](../operations/build-deploy-observability.md).

## End-to-end request flow

Taking `GET /catalogue?tags=blue&page=1&size=5` as an example:

```
HTTP request
  → middleware.Instrument (latency histogram)
  → mux.Router match "/catalogue"
  → httptransport.Server
      ServerBefore: extract trace context from headers
      decodeListRequest → listRequest{Tags, Order, PageNum, PageSize}
      circuit breaker "List"
        → TraceServer span "GET /catalogue"
          → MakeListEndpoint → loggingMiddleware.List → catalogueService.List (SQL)
      encodeListResponse → JSON array
```

Because the database is reached on every request, the circuit breakers sit
in front of the only external dependency.

## Error propagation

1. `catalogueService` logs the raw driver error and returns `ErrDBConnection`
   (or `ErrNotFound` from `Get`).
2. The logging middleware logs the sentinel error.
3. The endpoint returns the error; the circuit breaker counts it as a failure.
4. go-kit invokes `encodeError`, which writes 404 for `ErrNotFound` and 500 for
   everything else, with a JSON body.

Because every failed call — including legitimate not-found lookups — returns an
endpoint error, repeated 404s also count toward tripping the `Get` breaker.

`Tags` is lenient: a scan error on an individual row is logged and the row is
skipped, rather than failing the request.

## Notable quirks

- `service.go` contains a deliberate `time.Sleep(0 * time.Millisecond)` in
  `List` marked `// DEMO: Change 0 to 850`, used to inject latency for
  observability demos.
- An unused helper `contains` remains in `service.go`.
- The project is marked **DEPRECATED** in the README and builds with Go 1.7-era
  dependencies (`golang.org/x/net/context`, vendored via `gvt`).
