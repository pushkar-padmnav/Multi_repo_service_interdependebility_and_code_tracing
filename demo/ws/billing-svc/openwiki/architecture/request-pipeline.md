---
type: architecture
title: HTTP Request Pipeline
description: How the billing service composes its logger, domain service, logging middleware, go-kit endpoints, OpenTracing spans, gorilla/mux routes, circuit breakers and Prometheus instrumentation into one http.Handler, and how requests and errors flow through it.
tags: [architecture, go-kit, http, tracing, metrics, middleware]
verified:
  - by: openwiki/0.9.0
    at: 2026-11-30T12:14:36.163Z
sources:
  - id: openwiki-source-7ee55b5944ae99b39712fb2f
    resource: repo://endpoints.go
  - id: openwiki-source-aa0a5955273497a24e549f04
    resource: repo://logging.go
  - id: openwiki-source-7a406599a09e47d28454bb44
    resource: repo://transport.go
  - id: openwiki-source-c6de065b5d86281b2c4d916b
    resource: repo://wiring.go
generated: { by: "claude-code", at: "2026-11-30T12:14:36.163Z" }
---

# HTTP Request Pipeline

<!-- openwiki: broken internal link [/openwiki/operations/runtime-and-deployment.md] link "/openwiki/operations/runtime-and-deployment.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
<!-- openwiki: broken internal link [/openwiki/testing/test-strategy.md] link "/openwiki/testing/test-strategy.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
The billing service is a small [go-kit](https://github.com/go-kit/kit) application. All of the layering lives in the root `billing` package and is assembled by a single function, `WireUp` in `wiring.go`. The binary in `cmd/billingsvc` (see [Runtime Configuration and Deployment](/openwiki/operations/runtime-and-deployment.md)) and the component test (see [Testing Strategy](/openwiki/testing/test-strategy.md)) both obtain their handler from `WireUp`, so the pipeline described here is exactly what both production and tests exercise.

## Composition in `WireUp`

`WireUp(ctx, declineAmount, tracer, serviceName)` builds the layers inside-out and returns the outermost `http.Handler` together with the logger it created:

1. **Logger** – a go-kit logfmt logger on stderr, enriched with `ts` (UTC timestamp) and `caller` fields.
<!-- openwiki: broken internal link [/openwiki/concepts/billing-authorisation.md] link "/openwiki/concepts/billing-authorisation.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
2. **Service** – `NewAuthorisationService(declineAmount)` (domain rules in [Billing Authorisation Rules](/openwiki/concepts/billing-authorisation.md)), wrapped by `LoggingMiddleware(logger)`.
3. **Endpoints** – `MakeEndpoints(service, tracer)` adapts each service method into a go-kit `endpoint.Endpoint`, wrapped with an OpenTracing server span.
4. **Router** – `MakeHTTPHandler(ctx, endpoints, logger, tracer)` mounts the endpoints on a gorilla/mux router behind per-route circuit breakers, plus `/metrics`.
5. **HTTP middleware** – `middleware.Instrument` from `github.com/acmecorp/common/middleware` records latency into the `HTTPLatency` histogram, using the router as its `RouteMatcher`, and is merged around the router.

The `serviceName` argument is accepted but not used inside `WireUp`.

```
HTTP request
  └─ middleware.Instrument (http_request_duration_seconds)
      └─ mux.Router
          ├─ POST /billingAuth ─ go-kit http server ─ HandyBreaker(0.2) ─ TraceServer span ─ Authorise endpoint ─ loggingMiddleware ─ service
          ├─ GET  /health      ─ go-kit http server ─ HandyBreaker(0.2) ─ TraceServer span ─ Health endpoint    ─ loggingMiddleware ─ service
          └─      /metrics     ─ promhttp.Handler()
```

## Routes

| Method | Path | Decoder | Encoder | Notes |
| --- | --- | --- | --- | --- |
| POST | `/billingAuth` | `decodeAuthoriseRequest` | `encodeAuthoriseResponse` | Returns the `Authorisation` JSON (`authorised`, `message`). |
| GET | `/health` | `decodeHealthRequest` (no-op) | `encodeHealthResponse` | Returns `{"health": [...]}`. |
| any | `/metrics` | – | – | Prometheus exposition via `promhttp.Handler()`; not traced or circuit-broken. |

The router is created with `StrictSlash(false)`, so trailing-slash variants are not redirected and simply do not match. Comments in `service.go` describe `Authorise` as `GET /billingAuth`, but the router only registers `POST`.

## Tracing

Tracing is layered twice per request:

- `httptransport.ServerBefore(opentracing.FromHTTPRequest(tracer, ...))` extracts any incoming span context from HTTP headers into the request context.
- `opentracing.TraceServer(tracer, "POST /billingAuth" | "GET /health")` opens a server span around the endpoint.
- Inside each endpoint function, `stdopentracing.StartSpanFromContext` opens a child span (`authorize billing` or `health check`) tagged `service=billing`.

The tracer is whatever the caller passes in: a Zipkin tracer or `NoopTracer` from `main`, or `opentracing.GlobalTracer()` in the component test.

## Request decoding and response encoding

`decodeAuthoriseRequest` reads the whole body, unmarshals it into `AuthoriseRequest{Amount float32}`, and rejects any request whose `amount` is `0.0` – including a missing `amount` key – with an `*UnmarshalKeyError` that embeds the raw request body in its message. Malformed JSON returns the `encoding/json` error. Decoder errors never reach the endpoint or the service.

The Authorise endpoint never returns a Go error itself: it calls `s.Authorise` and places any service error in `AuthoriseResponse.Err`, returning `nil` as the endpoint error. `encodeAuthoriseResponse` then checks `resp.Err` and, if set, delegates to `encodeError`; otherwise it JSON-encodes only the inner `Authorisation`.

`encodeResponse` sets `Content-Type: application/json; charset=utf-8` and JSON-encodes the value.

## Error handling

`encodeError` is used both as the go-kit `ServerErrorEncoder` (decode failures, endpoint errors) and for service errors carried in `AuthoriseResponse`. It always:

- responds with **HTTP 500**, regardless of the error kind (bad input included);
- writes a JSON body `{"error": <message>, "status_code": 500, "status_text": "Internal Server Error"}`.

It calls `w.WriteHeader` before `w.Header().Set("Content-Type", ...)`, so the content-type header assignment happens after headers are flushed and does not take effect on error responses. go-kit's `ServerErrorLogger(logger)` logs transport-level errors.

`ErrInvalidJson` is declared in `transport.go` but unused.

## Circuit breakers

Each route wraps its endpoint with `circuitbreaker.HandyBreaker(breaker.NewBreaker(0.2))` (streadway/handy), i.e. a breaker that opens at a 20% failure rate. Each route gets its own breaker instance. Because the Authorise and Health endpoints always return a `nil` endpoint error (business errors travel inside the response value) and decode failures happen before the endpoint is invoked, ordinary validation failures do not count toward the breaker's failure rate.

## Logging middleware

`LoggingMiddleware` (`logging.go`) implements the `Middleware func(Service) Service` seam declared in `service.go`. For each call it logs, after the inner call returns, `method`, a `result` (`auth.Authorised` for Authorise, `len(health)` for Health) and the elapsed duration `took`. Note that the deferred logger reads the named return values, but the method body returns `mw.next.Authorise(amount)` directly, which assigns those named returns before the deferred function runs – so the logged result reflects the actual outcome. The request amount and errors are not logged.

## Metrics

`wiring.go` defines a package-level `HTTPLatency` histogram vector named `http_request_duration_seconds` with labels `method`, `path`, `status_code`, `isWS` and default buckets, registered in `init()` via `prometheus.MustRegister`. Because registration happens at package init, the package can only be initialised once per process; calling `WireUp` repeatedly is fine because it reuses the same collector. The histogram is exposed at `/metrics`.

## Extension seams

- New business behavior: add a method to `Service`, implement it on `service` and `loggingMiddleware`, add an endpoint in `endpoints.go`, and mount it in `MakeHTTPHandler`.
- New cross-cutting service behavior: write another `Middleware` and wrap it in the service block of `WireUp`.
- New HTTP-level behavior: append to the `httpMiddleware` slice in `WireUp`.

## Related pages

<!-- openwiki: broken internal link [/openwiki/concepts/billing-authorisation.md] link "/openwiki/concepts/billing-authorisation.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
- [Billing Authorisation Rules](/openwiki/concepts/billing-authorisation.md)
<!-- openwiki: broken internal link [/openwiki/operations/runtime-and-deployment.md] link "/openwiki/operations/runtime-and-deployment.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
- [Runtime Configuration and Deployment](/openwiki/operations/runtime-and-deployment.md)
<!-- openwiki: broken internal link [/openwiki/testing/test-strategy.md] link "/openwiki/testing/test-strategy.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
- [Testing Strategy](/openwiki/testing/test-strategy.md)
