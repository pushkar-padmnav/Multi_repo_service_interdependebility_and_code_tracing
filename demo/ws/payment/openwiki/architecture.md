---
type: "Reference"
title: "Architecture and Request Flow"
description: "How the payment service is layered with go-kit (service, logging middleware, traced endpoints, HTTP transport with circuit breakers, Prometheus-instrumented wiring) and how the binary starts up."
tags: [architecture, go-kit, tracing, metrics, startup]
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-12-01T12:26:30.975Z
sources:
  - id: openwiki-source-dab9b52fbf5a99d2271d05bd
    resource: repo://cmd/paymentsvc/main.go
  - id: openwiki-source-7ee55b5944ae99b39712fb2f
    resource: repo://endpoints.go
  - id: openwiki-source-aa0a5955273497a24e549f04
    resource: repo://logging.go
  - id: openwiki-source-582b7d514f988de607620090
    resource: repo://service_test.go
  - id: openwiki-source-7c1503621226f87f62b74fe2
    resource: repo://service.go
  - id: openwiki-source-7a406599a09e47d28454bb44
    resource: repo://transport.go
  - id: openwiki-source-c6de065b5d86281b2c4d916b
    resource: repo://wiring.go
generated: { by: "claude-code", at: "2026-12-01T12:26:30.975Z" }
---

# Architecture and Request Flow

The payment service is a single Go package (`payment`, at the repository root) plus a thin `main` in `cmd/paymentsvc/`. It follows the [go-kit](https://github.com/go-kit/kit) layering: a business **service**, wrapped by **middleware**, exposed as **endpoints**, mounted onto an **HTTP transport**, and assembled by a **wiring** function.

```
HTTP request
  └─ weaveworks middleware.Instrument (Prometheus latency histogram)   wiring.go
      └─ gorilla/mux router                                            transport.go
          └─ go-kit httptransport.Server (decode / encode, tracing)    transport.go
              └─ circuit breaker (handy breaker, 0.2 failure ratio)    transport.go
                  └─ traced endpoint                                   endpoints.go
                      └─ loggingMiddleware                             logging.go
                          └─ service (authorisation logic)            service.go
```

## Service layer (`service.go`)

The `Service` interface has two methods:

- `Authorise(total float32) (Authorisation, error)`
- `Health() []Health`

`NewAuthorisationService(declineOverAmount float32)` returns the only implementation. Its decision rule in `Authorise`:

| Amount | Result |
|---|---|
| `== 0` or `< 0` | returns `ErrInvalidPaymentAmount` ("Invalid payment amount") and an empty `Authorisation` |
| `<= declineOverAmount` | `Authorised: true`, message `"Payment authorised"` |
| `> declineOverAmount` | `Authorised: false`, message `"Payment declined: amount exceeds <limit formatted %.2f>"` |

There is no persistence, card handling or external call — the threshold is the whole business rule.

`Health()` always returns a one-element slice: `{service: "payment", status: "OK", time: time.Now().String()}`.

A `Middleware` type (`func(Service) Service`) is defined for decorating the service.

## Logging middleware (`logging.go`)

`LoggingMiddleware(logger)` wraps a `Service`. After each call it logs (via go-kit `log`) the method name, a result (`auth.Authorised` for `Authorise`, `len(health)` for `Health`) and the elapsed time (`took`).

## Endpoints (`endpoints.go`)

`MakeEndpoints(s, tracer)` builds an `Endpoints` struct with `AuthoriseEndpoint` and `HealthEndpoint`. Each is wrapped by go-kit's `opentracing.TraceServer` with operation names `"POST /paymentAuth"` and `"GET /health"`, and each endpoint function additionally starts a child span (`"authorize payment"` / `"health check"`) tagged `service=payment`.

`MakeAuthoriseEndpoint` casts the request to `AuthoriseRequest{Amount float32}` and returns `AuthoriseResponse{Authorisation, Err}`. Note that the service error is carried *inside* the response; the endpoint itself always returns a nil error, so it is the response encoder that turns `Err` into an HTTP error (see [HTTP API](http-api.md)).

## HTTP transport (`transport.go`)

`MakeHTTPHandler(ctx, endpoints, logger, tracer)` builds a gorilla `mux.Router` with:

- `POST /paymentAuth` → authorise endpoint
- `GET /health` → health endpoint
- `/metrics` → `promhttp.Handler()` (Prometheus exposition)

Both go-kit routes wrap their endpoint in `circuitbreaker.HandyBreaker(breaker.NewBreaker(0.2))`, use a shared error encoder (`encodeError`, always HTTP 500), log transport errors to the logger, and extract an incoming trace context from HTTP headers via `opentracing.FromHTTPRequest`.

## Wiring (`wiring.go`)

`WireUp(ctx, declineAmount, tracer, serviceName)` returns an `http.Handler` and a logger. It:

1. Creates a logfmt logger on stderr with `ts` and `caller` fields.
2. Builds the service with `NewAuthorisationService(declineAmount)` and wraps it in `LoggingMiddleware`.
3. Builds endpoints and the router.
4. Wraps the router with `middleware.Instrument` from `weaveworks/common`, recording into the `http_request_duration_seconds` histogram (labels `method`, `path`, `status_code`, `isWS`; default buckets). The histogram is registered with Prometheus in the package `init()`.

`serviceName` is accepted but not used inside `WireUp`.

## Process startup (`cmd/paymentsvc/main.go`)

Flags:

| Flag | Default | Meaning |
|---|---|---|
| `-port` | `8080` | HTTP listen port |
| `-zipkin` | value of `$ZIPKIN` | Zipkin collector URL; empty disables tracing |
| `-decline` | `105` | Decline payments over this amount |

Startup sequence:

1. Discovers the local IP by "dialling" UDP `8.8.8.8:80` (no packet is sent; exits on error).
2. If no Zipkin address is set, uses `opentracing.NoopTracer`; otherwise creates a Zipkin HTTP collector and tracer recording as service `payment` at `host:port`. The tracer is installed as the global tracer.
3. Calls `payment.WireUp` and serves it with `http.ListenAndServe(":"+port, handler)` in a goroutine.
4. Waits for either a server error or `SIGINT`/`SIGTERM`, then logs `exit`.

Related: [Quickstart](quickstart.md), [HTTP API](http-api.md).
